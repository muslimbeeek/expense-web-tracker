import json
import logging
import threading
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from http.server import ThreadingHTTPServer
from pathlib import Path

import psycopg
import pytest

from src import auth as auth_module
from src.auth import hash_passwd, jwt_create, jwt_verify, verify_passwd
from src.logging_config import configure_logging, set_request_id
from src.router import route_request
from src.server import ExpenseRequestHandler
from src.services import auth_service, expense_service


class FakeStore:
    """In-memory replacement for PostgreSQL repositories during API tests."""

    def __init__(self) -> None:
        self.users: list[dict] = []
        self.expenses: list[dict] = []
        self.next_uid = 1
        self.next_eid = 1

    def create_user(self, email: str, passwd_hash: str):
        now = datetime.now(UTC)
        user = {
            "id": self.next_uid,
            "email": email,
            "password_hash": passwd_hash,
            "created_at": now,
        }
        self.next_uid += 1
        self.users.append(user)
        return (user["id"], user["email"], user["created_at"])

    def get_user_by_email(self, email: str):
        for u in self.users:
            if u["email"] == email:
                return (u["id"], u["email"], u["password_hash"], u["created_at"])
        return None

    def create_expense(
        self,
        user_id: int,
        title: str,
        amount: float,
        category: str,
        expense_date: date,
    ):
        now = datetime.now(UTC)
        row = {
            "id": self.next_eid,
            "user_id": user_id,
            "title": title,
            "amount": Decimal(f"{amount:.2f}"),
            "category": category,
            "expense_date": expense_date,
            "created_at": now,
        }
        self.next_eid += 1
        self.expenses.append(row)
        return self._to_tuple(row)

    def get_expenses_by_user(
        self,
        user_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
    ):
        matched = [
            r
            for r in self.expenses
            if r["user_id"] == user_id
            and (start_date is None or r["expense_date"] >= start_date)
            and (end_date is None or r["expense_date"] <= end_date)
        ]
        matched.sort(key=lambda r: (r["expense_date"], r["id"]), reverse=True)
        return [self._to_tuple(r) for r in matched]

    def get_expense_by_id(self, expense_id: int, user_id: int):
        for r in self.expenses:
            if r["id"] == expense_id and r["user_id"] == user_id:
                return self._to_tuple(r)
        return None

    def update_expense(
        self,
        expense_id: int,
        user_id: int,
        title: str,
        amount: float,
        category: str,
        expense_date: date,
    ):
        for r in self.expenses:
            if r["id"] == expense_id and r["user_id"] == user_id:
                r["title"] = title
                r["amount"] = Decimal(f"{amount:.2f}")
                r["category"] = category
                r["expense_date"] = expense_date
                return self._to_tuple(r)
        return None

    def delete_expense(self, expense_id: int, user_id: int):
        for idx, r in enumerate(self.expenses):
            if r["id"] == expense_id and r["user_id"] == user_id:
                self.expenses.pop(idx)
                return (expense_id,)
        return None

    @staticmethod
    def _to_tuple(r: dict) -> tuple:
        return (
            r["id"],
            r["user_id"],
            r["title"],
            r["amount"],
            r["category"],
            r["expense_date"],
            r["created_at"],
        )


@pytest.fixture()
def store(monkeypatch: pytest.MonkeyPatch) -> FakeStore:
    fake = FakeStore()
    monkeypatch.setattr(auth_service, "create_user", fake.create_user)
    monkeypatch.setattr(auth_service, "get_user_by_email", fake.get_user_by_email)
    monkeypatch.setattr(expense_service, "create_expense", fake.create_expense)
    monkeypatch.setattr(expense_service, "get_expenses_by_user", fake.get_expenses_by_user)
    monkeypatch.setattr(expense_service, "get_expense_by_id", fake.get_expense_by_id)
    monkeypatch.setattr(expense_service, "update_expense", fake.update_expense)
    monkeypatch.setattr(expense_service, "delete_expense", fake.delete_expense)
    return fake


def test_password_hash_and_jwt_roundtrip() -> None:
    hashed = hash_passwd("secret123")
    assert hashed != "secret123"
    assert verify_passwd("secret123", hashed) is True
    assert verify_passwd("wrong", hashed) is False

    token = jwt_create(42)
    claims = jwt_verify(token)
    assert claims["sub"] == "42"

    expired = jwt_create(42, expires_minutes=-1)
    with pytest.raises(ValueError, match="Invalid or expired token"):
        jwt_verify(expired)


def test_register_and_login_flows(store: FakeStore) -> None:
    status, reg_body = route_request(
        "POST",
        "/auth/register",
        body={"email": "  Ali@Example.com ", "password": "secret123"},
    )
    assert status == 201
    assert reg_body["user"]["id"] == 1
    assert reg_body["user"]["email"] == "ali@example.com"

    dup_status, dup_body = route_request(
        "POST",
        "/auth/register",
        body={"email": "ali@example.com", "password": "secret123"},
    )
    assert dup_status == 400
    assert dup_body["error"] == "Email already registered"

    bad_status, _ = route_request(
        "POST",
        "/auth/register",
        body={"email": "bad-email", "password": "123"},
    )
    assert bad_status == 400

    login_status, login_body = route_request(
        "POST",
        "/auth/login",
        body={"email": "ali@example.com", "password": "secret123"},
    )
    assert login_status == 200
    assert login_body["user_id"] == 1
    assert login_body["access_token"]

    fail_status, _ = route_request(
        "POST",
        "/auth/login",
        body={"email": "ali@example.com", "password": "wrong"},
    )
    assert fail_status == 401


def _auth_header_for(email: str) -> dict[str, str]:
    route_request("POST", "/auth/register", body={"email": email, "password": "secret123"})
    _, login_data = route_request(
        "POST",
        "/auth/login",
        body={"email": email, "password": "secret123"},
    )
    return {"Authorization": f"Bearer {login_data['access_token']}"}


def test_expense_crud_and_ownership_isolation(store: FakeStore) -> None:
    hdr_a = _auth_header_for("alice@example.com")
    hdr_b = _auth_header_for("bob@example.com")

    unauth_status, _ = route_request("GET", "/expenses")
    assert unauth_status == 401

    bad_tok_status, _ = route_request(
        "GET",
        "/expenses",
        headers={"Authorization": "Bearer not.a.jwt"},
    )
    assert bad_tok_status == 401

    st, created = route_request(
        "POST",
        "/expenses",
        headers=hdr_a,
        body={
            "title": "  Fresh Coffee ",
            "amount": 4.5,
            "category": "groceries",
            "expense_date": "2026-12-05",
        },
    )
    assert st == 201
    exp = created["expense"]
    assert exp["title"] == "Fresh Coffee"
    assert exp["category"] == "Groceries"
    assert exp["amount"] == 4.5
    assert exp["expense_date"] == "2026-12-05"
    exp_id = exp["id"]

    # User B cannot view, update, or delete User A's expense
    assert route_request("GET", f"/expenses/{exp_id}", headers=hdr_b)[0] == 404
    assert (
        route_request(
            "PUT",
            f"/expenses/{exp_id}",
            headers=hdr_b,
            body={
                "title": "Stolen",
                "amount": 10,
                "category": "Others",
                "expense_date": "2026-12-05",
            },
        )[0]
        == 404
    )
    assert route_request("DELETE", f"/expenses/{exp_id}", headers=hdr_b)[0] == 404

    # User A can update and delete
    upd_st, upd_body = route_request(
        "PUT",
        f"/expenses/{exp_id}",
        headers=hdr_a,
        body={
            "title": "Coffee Beans",
            "amount": 12.25,
            "category": "Groceries",
            "expense_date": "2026-12-06",
        },
    )
    assert upd_st == 200
    assert upd_body["expense"]["title"] == "Coffee Beans"

    del_st, del_body = route_request("DELETE", f"/expenses/{exp_id}", headers=hdr_a)
    assert del_st == 200
    assert del_body == {"deleted": True}
    assert route_request("GET", f"/expenses/{exp_id}", headers=hdr_a)[0] == 404


def test_expense_validation_and_router_errors(store: FakeStore) -> None:
    hdr = _auth_header_for("val@example.com")

    assert (
        route_request(
            "POST",
            "/expenses",
            headers=hdr,
            body={
                "title": "Bool Amount",
                "amount": True,
                "category": "Groceries",
                "expense_date": "2026-12-05",
            },
        )[0]
        == 400
    )
    assert (
        route_request(
            "POST",
            "/expenses",
            headers=hdr,
            body={
                "title": "Bad Cat",
                "amount": 10,
                "category": "Cars",
                "expense_date": "2026-12-05",
            },
        )[0]
        == 400
    )
    assert (
        route_request(
            "POST",
            "/expenses",
            headers=hdr,
            body={
                "title": "Bad Date",
                "amount": 10,
                "category": "Others",
                "expense_date": "12/05/2026",
            },
        )[0]
        == 400
    )
    assert route_request("GET", "/expenses/not-an-int", headers=hdr)[0] == 400
    assert route_request("DELETE", "/expenses", headers=hdr)[0] == 405
    assert route_request("GET", "/unknown", headers=hdr)[0] == 404


def test_date_range_filtering(store: FakeStore) -> None:
    hdr = _auth_header_for("filter@example.com")
    today = datetime.now(expense_service.DEFAULT_TZ).date()
    dates = [
        ("Today item", today.isoformat()),
        ("Last month item", (today - timedelta(days=20)).isoformat()),
        ("Quarter item", (today - timedelta(days=60)).isoformat()),
        ("Old item", (today - timedelta(days=150)).isoformat()),
    ]
    for title, dt in dates:
        st, _ = route_request(
            "POST",
            "/expenses",
            headers=hdr,
            body={"title": title, "amount": 5, "category": "Others", "expense_date": dt},
        )
        assert st == 201

    st_w, res_w = route_request("GET", "/expenses?period=week", headers=hdr)
    assert st_w == 200
    assert [e["title"] for e in res_w["expenses"]] == ["Today item"]

    st_m, res_m = route_request("GET", "/expenses?period=month", headers=hdr)
    assert st_m == 200
    assert len(res_m["expenses"]) == 2

    st_q, res_q = route_request("GET", "/expenses?period=3months", headers=hdr)
    assert st_q == 200
    assert len(res_q["expenses"]) == 3

    start = (today - timedelta(days=65)).isoformat()
    end = (today - timedelta(days=15)).isoformat()
    st_c, res_c = route_request(
        "GET",
        f"/expenses?start_date={start}&end_date={end}",
        headers=hdr,
    )
    assert st_c == 200
    assert {e["title"] for e in res_c["expenses"]} == {"Last month item", "Quarter item"}

    assert route_request("GET", "/expenses?period=bogus", headers=hdr)[0] == 400
    assert (
        route_request(
            "GET",
            "/expenses?start_date=2026-12-10&end_date=2026-12-01",
            headers=hdr,
        )[0]
        == 400
    )


def test_http_server_end_to_end(store: FakeStore) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), ExpenseRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base = f"http://127.0.0.1:{port}"

        def req(method: str, path: str, body: dict | None = None, token: str | None = None):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            r = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(r) as resp:
                    raw = resp.read().decode("utf-8")
                    return resp.status, dict(resp.headers), json.loads(raw) if raw else {}
            except urllib.error.HTTPError as err:
                raw = err.read().decode("utf-8")
                return err.code, dict(err.headers), json.loads(raw) if raw else {}

        opt_st, opt_hdrs, _ = req("OPTIONS", "/expenses")
        assert opt_st == 204
        assert opt_hdrs["Access-Control-Allow-Origin"] == "*"

        st, _, reg = req("POST", "/auth/register", {"email": "http@example.com", "password": "secret123"})
        assert st == 201
        assert reg["user"]["email"] == "http@example.com"

        st, _, login = req("POST", "/auth/login", {"email": "http@example.com", "password": "secret123"})
        assert st == 200
        tok = login["access_token"]

        today_iso = datetime.now(expense_service.DEFAULT_TZ).date().isoformat()
        st, _, created = req(
            "POST",
            "/expenses",
            {"title": "HTTP Lunch", "amount": 15.75, "category": "Leisure", "expense_date": today_iso},
            token=tok,
        )
        assert st == 201
        assert created["expense"]["amount"] == 15.75

        st, _, listed = req("GET", "/expenses?period=week", token=tok)
        assert st == 200
        assert len(listed["expenses"]) == 1
    finally:
        server.shutdown()
        server.server_close()


def test_server_hides_internal_error_details(
    store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    route_request(
        "POST",
        "/auth/register",
        body={"email": "sec@example.com", "password": "secret123"},
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), ExpenseRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        base = f"http://127.0.0.1:{port}"

        def post_json(path: str, body: dict):
            data = json.dumps(body).encode("utf-8")
            req = urllib.request.Request(
                f"{base}{path}",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req) as resp:
                    raw = resp.read().decode("utf-8")
                    return resp.status, dict(resp.headers), json.loads(raw)
            except urllib.error.HTTPError as err:
                raw = err.read().decode("utf-8")
                return err.code, dict(err.headers), json.loads(raw)

        # Missing JWT_SECRET must become generic 500, not 401 leaking env var name
        monkeypatch.setattr(auth_module, "jwt_secret", None)
        st, hdrs, body = post_json(
            "/auth/login",
            {"email": "sec@example.com", "password": "secret123"},
        )
        assert st == 500
        assert body == {"error": "Internal server error"}
        assert "JWT_SECRET" not in json.dumps(body)
        assert hdrs["X-Content-Type-Options"] == "nosniff"
        assert hdrs["Cache-Control"] == "no-store"

        # Simulated DB error must never leak host, port, role, or exception text
        def fail_lookup(_email: str):
            raise RuntimeError(
                'password authentication failed for user "postgres" at 127.0.0.1:5432'
            )

        monkeypatch.setattr(auth_service, "get_user_by_email", fail_lookup)
        st, hdrs, body = post_json(
            "/auth/login",
            {"email": "sec@example.com", "password": "secret123"},
        )
        assert st == 500
        assert body == {"error": "Internal server error"}
        raw_lower = json.dumps(body).lower()
        for leaked in ("password", "postgres", "127.0.0.1", "5432"):
            assert leaked not in raw_lower
        assert hdrs["X-Content-Type-Options"] == "nosniff"
        assert hdrs["Cache-Control"] == "no-store"
    finally:
        server.shutdown()
        server.server_close()


def test_register_unique_violation_returns_400(
    store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def raise_unique(_email: str, _passwd_hash: str):
        raise psycopg.errors.UniqueViolation(
            'duplicate key value violates unique constraint "users_email_key"'
        )

    monkeypatch.setattr(auth_service, "create_user", raise_unique)
    st, body = route_request(
        "POST",
        "/auth/register",
        body={"email": "race@example.com", "password": "secret123"},
    )
    assert st == 400
    assert body == {"error": "Email already registered"}
    assert "users_email_key" not in json.dumps(body)


def test_logging_redacts_secrets_and_writes_file(tmp_path: Path) -> None:
    app_logger = configure_logging(level_name="INFO", log_dir=tmp_path)
    test_logger = logging.getLogger("src.test_logging")
    set_request_id("req-abc123")
    try:
        test_logger.warning(
            "Failed auth Bearer super.jwt.token postgresql://alice:topsecret@127.0.0.1:5432/db password=hunter2"
        )
        for handler in logging.getLogger().handlers:
            handler.flush()
    finally:
        set_request_id("-")

    assert app_logger.name == "src"
    log_file = tmp_path / "app.log"
    assert log_file.exists()
    contents = log_file.read_text(encoding="utf-8")
    assert "[req-abc123]" in contents
    assert "+05:00" in contents
    assert "super.jwt.token" not in contents
    assert "topsecret" not in contents
    assert "hunter2" not in contents
    assert "[REDACTED]" in contents
