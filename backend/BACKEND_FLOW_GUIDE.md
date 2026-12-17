# Expense Tracker Backend — Complete Offline Flow & Architecture Guide

> **How to use this guide offline:** Every diagram is embedded both as Mermaid syntax and as pre-rendered `.png` files in [`./docs/diagrams/`](./docs/diagrams/). For an interactive click-through version (with a step-by-step request simulator, glossary, and code-attribute inspector), open [`./docs/backend_guide_offline.html`](./docs/backend_guide_offline.html) in any browser with **no internet connection**.

---

## 0. Backend Mental Model (Beginner Quick-Start)

If you have never built a backend before, think of this application as a **6-stage assembly line** triggered every time a client (browser, frontend app, or `curl`) sends an HTTP request:

1. **HTTP Server (`src/server.py`)** — Listens on a TCP port (`127.0.0.1:8000` by default). Reads raw HTTP bytes (method, URL path, headers, body) and turns the Python return tuple `(status_code, dict)` back into HTTP response bytes + JSON + CORS headers.
2. **Router (`src/router.py`)** — Looks only at the HTTP **method** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`) and **path** (`/auth/register`, `/auth/login`, `/expenses`, `/expenses/12`) and picks which handler function should run.
3. **Handlers (`src/handlers/`)** — The "HTTP translators." They pull fields out of `headers` and `payload` (the parsed JSON `dict`), call the service layer, catch Python exceptions (`PermissionError`, `ValueError`), and convert them into HTTP status codes (`200`, `201`, `400`, `401`, `404`).
4. **Auth Utilities (`src/auth.py`)** — Security tools: hashes passwords with `bcrypt` (`hash_passwd`), checks passwords (`verify_passwd`), and creates/verifies signed JSON Web Tokens (`jwt_create`, `jwt_verify`) using `PyJWT` (`HS256`).
5. **Services (`src/services/`)** — Pure business rules and input validation (e.g., email has `@` and `.`, password length `>= 6`, `amount > 0`, `title` is non-empty, expense belongs to user). Services know **nothing** about HTTP headers or raw SQL.
6. **Repositories (`src/repositories/`) + DB (`src/db.py`)** — Run parameterized SQL (`%s`) against PostgreSQL using `psycopg`. Every query opens a transaction via `get_connection()`, commits if everything succeeds, or rolls back if an error occurs.

### Key Terms & Python Concepts Used Everywhere in This Repo

![Backend Visual Cheat Sheet](./docs/diagrams/04_backend_cheatsheet.png)

> **Restaurant Analogy (Fastest Mental Model):** Think of `server.py` as the **receptionist** checking your envelope (`JSON` + `CORS`), `router.py` as the **order dispatcher**, `handlers/` as **waiters**, `auth.py` as the **security guard & wristband stamper**, `services/` as the **head chef** enforcing rules (`amount > 0`, valid email), `repositories/` as **pantry clerks** writing safe `%s` SQL slips, and `db.py` + PostgreSQL as the **vault** (`commit` saves, `rollback` undoes).

| Term / Syntax | What It Means in Plain English | Where You See It |
| --- | --- | --- |
| `HTTP Method` | Verb telling the server what action to take (`GET` read, `POST` create, `PUT`/`PATCH` update, `DELETE` remove, `OPTIONS` browser CORS preflight). | `src/server.py`, `src/router.py` |
| `Status Code` | 3-digit result code: `200` OK, `201` Created, `204` No Content, `400` Bad Input, `401` Not Authenticated, `403` Forbidden, `404` Not Found, `405` Method Not Allowed, `500` Server Crash. | `src/server.py`, `src/router.py`, `src/handlers/*` |
| `CORS Headers` | HTTP headers (`Access-Control-Allow-*`) telling browsers which frontend origins, methods, and headers are allowed to call this API. | `_cors_headers()` in `src/server.py` |
| `JSON` | Text format (`{"email": "a@b.com"}`) sent in request/response bodies. Converted to Python `dict` via `json.loads()` and back via `json.dumps()`. | `_read_json_body()` & `_send_json()` in `src/server.py` |
| `bcrypt` | One-way password hashing algorithm with a random salt. You never store plain passwords; you store `password_hash` and verify with `bcrypt.checkpw()`. | `src/auth.py` |
| `JWT (Bearer Token)` | A signed string (`header.payload.signature`) returned at login. Sent back by the client in `Authorization: Bearer <token>` so the server knows which `user_id` is making the request without storing session state in memory. | `src/auth.py`, `src/server.py`, `src/handlers/expense_handler.py` |
| `@contextmanager` | Python decorator letting `with get_connection() as conn:` automatically run setup (`connect`), `commit` on success, `rollback` on exception, and `close` in `finally`. | `src/db.py` |
| `Parameterized SQL (%s)` | Passing values separately (`cur.execute("... WHERE id = %s", (expense_id,))`) instead of string formatting. `psycopg` safely escapes inputs, preventing SQL injection. | `src/repositories/*.py` |
| `tuple[int, dict]` | Every router and handler function returns a 2-element tuple: `(http_status_code, response_dictionary)`. | `src/router.py`, `src/handlers/*.py` |

---

## 1. High-Level Architecture & Request Lifecycle

![Layered Architecture Diagram](./docs/diagrams/01_layered_architecture.png)

```mermaid
flowchart TB
    Client["Client (Browser / Frontend / curl)"]
    Server["src/server.py\nThreadingHTTPServer + ExpenseRequestHandler\nCORS, _read_json_body(), _extract_user_id(), _send_json()"]
    Router["src/router.py\nroute_request(method, path, headers, body)\n400 / 404 / 405"]
    AuthH["src/handlers/auth_handler.py\nhandle_register, handle_login"]
    ExpH["src/handlers/expense_handler.py\n_extract_user_id, CRUD handlers"]
    AuthUtil["src/auth.py\nhash_passwd, verify_passwd, jwt_create, jwt_verify"]
    AuthSvc["src/services/auth_service.py\nregister_user, login_user"]
    ExpSvc["src/services/expense_service.py\n_validate_*, *_user_expense"]
    UserRepo["src/repositories/user_repo.py\ncreate_user, get_user_by_email, get_user_by_id"]
    ExpRepo["src/repositories/expenses_repo.py\ncreate_expense, get_expenses_by_user, get_expense_by_id, update_expense, delete_expense"]
    DB["src/db.py\nget_connection() context manager"]
    Config["src/config.py\nLoads .env: DATABASE_URL, JWT_SECRET"]
    PG[("PostgreSQL\nsql/schema.sql\nusers & expenses")]

    Client -->|"HTTP/1.1 + JSON"| Server
    Server -.->|"TODO: calls handle_request()"| Router
    Server -.->|"TODO: calls decode_token()"| AuthUtil
    Router -->|"/auth/*"| AuthH
    Router -->|"/expenses*"| ExpH
    ExpH -.->|"calls jwt_decode()"| AuthUtil
    AuthH --> AuthSvc
    ExpH --> ExpSvc
    AuthSvc --> AuthUtil
    AuthSvc --> UserRepo
    ExpSvc --> ExpRepo
    UserRepo --> DB
    ExpRepo --> DB
    DB -.->|"database_url"| Config
    AuthUtil -.->|"jwt_secret"| Config
    DB -->|"Parameterized SQL"| PG
```

### Step-by-Step Request Lifecycle (Incoming Bytes -> Outgoing JSON)

1. **TCP Connection & Thread Dispatch (`src/server.py` -> `main()`):**
   - `ThreadingHTTPServer((host, port), ExpenseRequestHandler)` listens on `HOST` (default `"127.0.0.1"`) and `PORT` (default `8000`).
   - Each incoming TCP connection spawns a worker thread running `ExpenseRequestHandler` (a subclass of Python's `http.server.BaseHTTPRequestHandler` with `protocol_version = "HTTP/1.1"`).
2. **HTTP Method Entry (`do_OPTIONS`, `do_GET`, `do_POST`, `do_PUT`, `do_PATCH`, `do_DELETE`):**
   - If the browser sends an `OPTIONS` CORS preflight request, `do_OPTIONS()` immediately replies `204 No Content` with `Content-Length: 0` and `_cors_headers()`.
   - For `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, the corresponding `do_*` method calls `self._dispatch(method)`.
3. **URL & Query Parsing (`_dispatch`):**
   - `urlparse(self.path)` splits `/expenses/5?foo=bar` into `path = "/expenses/5"` and `query = {"foo": "bar"}` via `parse_qs`.
4. **JSON Body Parsing (`_read_json_body`):**
   - Checks `self.headers.get("Content-Length")`. If missing or `"0"`, returns `(True, {})`.
   - If `Content-Length` is not an integer -> returns `(False, {"error": "Invalid Content-Length"})` -> `_dispatch` sends **`400 Bad Request`**.
   - Reads `length` bytes from `self.rfile`, decodes UTF-8, runs `json.loads(...)`. On `UnicodeDecodeError` or `json.JSONDecodeError`, sends **`400 Bad Request`** (`{"error": "Invalid JSON body"}`).
5. **JWT Extraction (`_extract_user_id` in `src/server.py` and/or `src/handlers/expense_handler.py`):**
   - Reads the `Authorization` header. If present, expects `"Bearer <token>"`.
   - Decodes and verifies the HS256 JWT signature and `exp` timestamp using `JWT_SECRET` (`src/auth.py`).
   - Invalid format or invalid/expired token produces **`401 Unauthorized`**. *(See Section 3 for the exact mismatch between `server.py`, `expense_handler.py`, and `auth.py`.)*
6. **URL Routing (`src/router.py` -> `route_request`):**
   - Normalizes method (`method.upper()`) and path (`path.split("?", 1)[0].rstrip("/") or "/"`).
   - Matches:
     - `POST /auth/register` -> `handle_register(req_body)`
     - `POST /auth/login` -> `handle_login(req_body)`
     - `GET /expenses` -> `handle_list_expenses(req_headers)`
     - `POST /expenses` -> `handle_create_expense(req_headers, req_body)`
     - `GET /expenses/<id>` -> `handle_get_expense(req_headers, expense_id)`
     - `PUT` or `PATCH /expenses/<id>` -> `handle_update_expense(req_headers, expense_id, req_body)`
     - `DELETE /expenses/<id>` -> `handle_delete_expense(req_headers, expense_id)`
   - Non-integer `<id>` -> `(400, {"error": "Expense ID must be an integer"})`.
   - Unsupported method on `/expenses` or `/expenses/<id>` -> `(405, {"error": "Method not allowed"})`.
   - Any other path -> `(404, {"error": "Route not found"})`.
7. **Handlers (`src/handlers/`) -> Services (`src/services/`) -> Repositories (`src/repositories/`):**
   - Handlers extract JSON fields (`payload.get(...)`), call service functions, and map `PermissionError` -> `401`, `ValueError` -> `400` (or `404` when `"not found"` is in the error message).
   - Services normalize and validate inputs (`clean_email`, `len(password) >= 6`, `clean_title`, `numeric_amount > 0`, `user_id > 0`, `expense_id > 0`), execute `bcrypt`/JWT operations (`src/auth.py`), and call repository functions.
   - Repositories open `with get_connection() as conn:` (`src/db.py`), open `with conn.cursor() as cur:`, run parameterized SQL (`%s`) against PostgreSQL, and return rows via `cur.fetchone()` or `cur.fetchall()`.
8. **Transaction Commit/Rollback & JSON Response (`src/db.py` -> `src/server.py`):**
   - Leaving `get_connection()` cleanly runs `conn.commit()`. Any exception runs `conn.rollback()` and re-raises.
   - In `server.py`, `_dispatch()` catches unhandled `ValueError` (`400`), `PermissionError` (`403`), or `Exception` (`500`), then `_send_json(status_code, payload)` serializes JSON (`json.dumps(payload).encode("utf-8")`), writes status, `Content-Type`, `Content-Length`, and CORS headers, and writes the body to `self.wfile`.

### Sequence Diagram (Login + Authenticated `POST /expenses` + Error Paths)

![Login and Authenticated Expense Sequence Diagram](./docs/diagrams/02_auth_expense_sequence.png)

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant Server as src/server.py
    participant Router as src/router.py
    participant Handler as src/handlers/
    participant Auth as src/auth.py
    participant Service as src/services/
    participant Repo as src/repositories/
    participant DB as PostgreSQL (src/db.py)

    rect rgb(236, 253, 245)
        Note over Client,DB: Phase 1: Login (POST /auth/login) -> JWT Issuance
        Client->>Server: POST /auth/login {"email","password"}
        Server->>Router: route_request("POST", "/auth/login", headers, body)
        Router->>Handler: handle_login(req_body)
        Handler->>Service: login_user(email, password)
        Service->>Repo: get_user_by_email(clean_email)
        Repo->>DB: SELECT id, email, password_hash, created_at FROM users WHERE email = %s
        DB-->>Repo: row tuple or None
        Service->>Auth: verify_passwd(password, stored_hash)
        Service->>Auth: jwt_create(user_id) -> HS256 JWT
        Handler-->>Client: 200 OK {"access_token","user_id","email"} (or 401 on ValueError)
    end

    rect rgb(239, 246, 255)
        Note over Client,DB: Phase 2: Authenticated POST /expenses + Error Paths
        Client->>Server: POST /expenses + Authorization: Bearer <jwt> + JSON body
        Server->>Server: _read_json_body() (400 if invalid JSON/Content-Length)
        Server->>Router: route_request("POST", "/expenses", headers, body)
        Router->>Handler: handle_create_expense(req_headers, req_body)
        Handler->>Auth: verify Bearer JWT (401 if missing/invalid/expired)
        Handler->>Service: create_user_expense(user_id, title, amount, category)
        Note right of Service: Raises ValueError -> 400 if invalid fields
        Service->>Repo: create_expense(...)
        Repo->>DB: INSERT INTO expenses (...) RETURNING ...
        Note right of DB: Constraint/SQL error -> conn.rollback() -> 500
        DB-->>Repo: committed row tuple
        Handler-->>Client: 201 Created {"expense": ...} + CORS headers
    end
```

---

## 2. File-by-File Deep Dive (Every File, Attribute, Function & Failure Mode)

### 2.1 `pyproject.toml` & `.python-version`
- **Purpose:** Project metadata and dependency lock specification (`uv`).
- **Python Version:** `>=3.12` (`.python-version` is `3.12`).
- **Runtime Dependencies:**
  - `bcrypt>=5.0.0` — password hashing (`src/auth.py`).
  - `psycopg[binary]>=3.3.9` — PostgreSQL driver (`src/db.py`, `src/repositories/user_repo.py`).
  - `pyjwt>=2.15.1` — JWT encoding/decoding (`src/auth.py`).
  - `python-dotenv>=1.2.4` — reads `.env` into `os.environ` (`src/config.py`).
- **Dev Dependencies:** `pyright>=1.1.414` (type checker), `pytest>=9.2.0` (test runner), `ruff>=0.17.6` (linter/formatter).

---

### 2.2 `sql/schema.sql`
- **Purpose:** Defines the PostgreSQL relational schema (`users` and `expenses`).
- **Tables & Columns:**
  - `users`:
    - `id SERIAL PRIMARY KEY` — auto-incrementing integer primary key.
    - `email VARCHAR(255) NOT NULL UNIQUE` — required, unique per account.
    - `password_hash TEXT NOT NULL` — stores bcrypt hash string (never plaintext).
    - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()` — UTC-aware timestamp filled automatically by Postgres.
  - `expenses`:
    - `id SERIAL PRIMARY KEY` — auto-incrementing integer primary key.
    - `user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE` — foreign key linking each expense to its owner; deleting a user automatically deletes all their expenses.
    - `title VARCHAR(255) NOT NULL` — expense description.
    - `amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0)` — fixed-point decimal (up to 8 digits before decimal, 2 after), must be strictly positive.
    - `category VARCHAR(50) NOT NULL CHECK (category IN ('Groceries', 'Leisure', 'Electronics', 'Utilities', 'Clothing', 'Health', 'Others'))` — must match one of those exact 7 TitleCase strings.
    - `expense_date DATE NOT NULL` — calendar date (`YYYY-MM-DD`).
    - `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()` — creation timestamp.
- **Failure Cases:** Inserting duplicate email raises `UniqueViolation`; `amount <= 0`, bad `category`, or `NULL` `expense_date` raises `CheckViolation` or `NotNullViolation`; invalid `user_id` raises `ForeignKeyViolation`.

---

### 2.3 `src/config.py`
- **Layer:** Configuration / Infrastructure.
- **Purpose:** Loads environment variables from `backend/.env` once at import time and fails fast if required secrets are missing.
- **Attributes & Module-Level Variables:**
  - `BASE_DIR: Path` — `Path(__file__).resolve().parent.parent` resolves to `backend/`.
  - `load_dotenv(BASE_DIR / ".env")` — populates `os.environ` from `.env` if present (does not overwrite already-set shell env vars by default).
  - `database_url: str | None` — `os.getenv("DATABASE_URL")`.
  - `jwt_secret: str | None` — `os.getenv("JWT_SECRET")`.
- **How It Connects:** Imported by `src/db.py` (`database_url`), `src/auth.py` (`jwt_secret`), and `src/repositories/user_repo.py` (`database_url`, currently unused there).
- **Failure & Edge Cases:**
  - Raises `RuntimeError("Missing DATABASE_URL")` immediately on import if `DATABASE_URL` is missing or empty `""`.
  - Raises `RuntimeError("Missing JWT_SECRET")` immediately on import if `JWT_SECRET` is missing or empty `""`.

---

### 2.4 `src/db.py`
- **Layer:** Infrastructure / Database Connection & Transaction Manager.
- **Purpose:** Provides a safe context manager that opens a PostgreSQL connection, commits on success, rolls back on error, and always closes the connection.
- **Key Function & Signature:**
  - `@contextmanager def get_connection()`
    - Checks `if not database_url: raise ValueError("DATABASE_URL is not set")`.
    - Calls `conn = psycopg.connect(database_url)`.
    - `try: yield conn; conn.commit()` — hands `conn` to the `with get_connection() as conn:` block, then commits the transaction when the block exits without raising.
    - `except Exception: conn.rollback(); raise` — undoes partial changes if any SQL or Python error occurred inside the `with` block, then re-raises the original exception.
    - `finally: conn.close()` — always releases the database connection socket.
- **How It Connects:** Called by every function in `src/repositories/user_repo.py` and `src/repositories/expenses_repo.py`. Uses `database_url` from `src/config.py`.
- **Failure & Edge Cases:** Raises `ValueError` if `database_url` is falsy; propagates `psycopg.OperationalError` (DB down/bad credentials) or `psycopg.errors.*` (constraint violations) up to callers.

---

### 2.5 `src/auth.py`
- **Layer:** Security / Cryptography Utility.
- **Purpose:** Wraps password hashing (`bcrypt`) and stateless token signing/verification (`PyJWT` with `HS256`).
- **Key Functions & Signatures:**
  - `hash_passwd(password: str) -> str`
    - Converts `password` to UTF-8 `bytes`, generates a random salt (`bcrypt.gensalt()`), hashes (`bcrypt.hashpw(...)`), and decodes back to `str` for DB storage.
  - `verify_passwd(plain_passwd: str, hashed_passwd: str) -> bool`
    - Encodes both strings to UTF-8 `bytes` and returns `bcrypt.checkpw(plain_passwd, hashed_passwd)` (`True` if match, `False` otherwise).
  - `jwt_create(user_id: int, expires_minutes: int = 30) -> str`
    - Uses `datetime.now(timezone.utc)` for `iat` (issued-at) and `now + timedelta(minutes=expires_minutes)` for `exp` (expiration, 30 min default).
    - Builds payload `{"sub": str(user_id), "iat": now, "exp": expires_at}`.
    - Signs with `jwt.encode(payload, jwt_secret, algorithm="HS256")` and returns the token string.
  - `jwt_verify(token: str)`
    - Decodes with `jwt.decode(token, jwt_secret, algorithms=['HS256'])` and returns the payload `dict`.
    - Catches `jwt.InvalidTokenError` (expired, tampered signature, malformed JWT) and raises `ValueError("Invalid or expired token") from exc`.
- **How It Connects:**
  - `src/services/auth_service.py` calls `hash_passwd`, `verify_passwd`, and `jwt_create`.
  - Intended to be called by `src/server.py` and `src/handlers/expense_handler.py` for token verification (see Section 3 for current function-name mismatches).
- **Failure & Edge Cases:**
  - `verify_passwd` raises `ValueError` if `hashed_passwd` is not a valid bcrypt hash string.
  - `jwt_verify` raises `ValueError("Invalid or expired token")` on expired, invalid, or wrongly signed tokens.

---

### 2.6 `src/repositories/user_repo.py`
- **Layer:** Repository (Data Access — `users` table).
- **Purpose:** Encapsulates all SQL queries against the `users` table.
- **Note on Unused Imports:** Lines 1–2 import `psycopg` and `from src.config import database_url`, neither of which is directly referenced in this file because `get_connection()` handles both.
- **Key Functions & Signatures:**
  - `create_user(email: str, passwd_hash: str)`
    - SQL: `INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id, email, created_at;`
    - Returns `cur.fetchone()` -> 3-tuple `(id, email, created_at)`.
  - `get_user_by_email(email: str)`
    - SQL: `SELECT id, email, password_hash, created_at FROM users WHERE email = %s;`
    - Returns `cur.fetchone()` -> 4-tuple `(id, email, password_hash, created_at)` or `None`.
  - `get_user_by_id(user_id: int)`
    - SQL: `SELECT id, email, password_hash, created_at FROM users WHERE id = %s;`
    - Returns `cur.fetchone()` -> 4-tuple `(id, email, password_hash, created_at)` or `None`.
- **How It Connects:** Uses `get_connection()` from `src/db.py`. Called by `src/services/auth_service.py` (`create_user`, `get_user_by_email`). (`get_user_by_id` is currently unused.)
- **Failure & Edge Cases:** Duplicate `email` raises `psycopg.errors.UniqueViolation`, triggering rollback in `get_connection()`.

---

### 2.7 `src/repositories/expenses_repo.py`
- **Layer:** Repository (Data Access — `expenses` table).
- **Purpose:** Encapsulates all CRUD SQL queries against `expenses`, enforcing ownership at the SQL level via `AND user_id = %s`.
- **Key Functions & Signatures:**
  - `create_expense(user_id: int, title: str, amount, category: str, expense_date)`
    - SQL: `INSERT INTO expenses(user_id, title, amount, category, expense_date) VALUES (%s, %s, %s, %s,%s) RETURNING id, user_id, title, amount, category, expense_date, created_at;`
    - Returns 7-tuple `row` (`cur.fetchone()`).
  - `get_expenses_by_user(user_id: int)`
    - SQL: `SELECT id, user_id, title, amount, category, expense_date, created_at FROM expenses WHERE user_id = %s ORDER BY expense_date DESC, id DESC;`
    - Returns `list[tuple]` (`cur.fetchall()`). *(Note: line 21 has a trailing comma after `cur.execute(...)`, which evaluates to a discarded 1-tuple `(None,)` and does not break execution, though `ruff` flags it.)*
  - `get_expense_by_id(expense_id: int, user_id: int)`
    - SQL: `SELECT id, user_id, title, amount, category, expense_date, created_at FROM expenses WHERE id = %s AND user_id = %s;`
    - Returns 7-tuple `row` or `None` (returns `None` both when `id` doesn't exist and when it belongs to another user).
  - `delete_expense(expense_id: int, user_id: int)`
    - SQL: `DELETE FROM expenses WHERE  id = %s AND user_id = %s  RETURNING id;`
    - Returns 1-tuple `(id,)` or `None`.
  - `update_expense(expense_id: int, user_id: int, title: str, amount, category: str, expense_date)`
    - SQL: `UPDATE expenses SET title = %s, amount = %s, category = %s, expense_date = %s WHERE id = %s AND user_id = %s RETURNING id, user_id, title, amount, category, expense_date, created_at;`
    - Returns 7-tuple `row` or `None`.
- **How It Connects:** Uses `get_connection()` from `src/db.py`. Called by `src/services/expense_service.py`.
- **Failure & Edge Cases:** Violating `amount > 0`, `category IN (...)`, `expense_date NOT NULL`, or `user_id` FK raises `psycopg.Error`, causing rollback in `get_connection()`.

---

### 2.8 `src/services/auth_service.py`
- **Layer:** Service (Business Logic — Authentication).
- **Purpose:** Validates registration/login input, prevents duplicate email accounts, verifies passwords, and issues JWTs.
- **Key Functions & Signatures:**
  - `register_user(email: str, password: str)`
    - Normalizes `clean_email = email.strip().lower()`.
    - Validates `"@" in clean_email`, non-empty `local_part`, and `"." in domain_part` -> else raises `ValueError("Invalid email")`.
    - Validates `password` truthy and `len(password) >= 6` -> else raises `ValueError("Password must be at least 6 characters")`.
    - Checks `get_user_by_email(clean_email) is not None` -> raises `ValueError("Email already registered")`.
    - Calls `hash_passwd(password)` and `create_user(clean_email, passwd_hash)`. Returns the 3-tuple `(id, email, created_at)`.
  - `login_user(email: str, password: str)`
    - Normalizes `clean_email = email.strip().lower()`.
    - If empty email or password -> raises `ValueError("Invalid email or password")`.
    - Calls `get_user_by_email(clean_email)`. If `None` -> raises `ValueError("Invalid email or password")`.
    - Unpacks `user_id, _, stored_hash, _ = user`.
    - Calls `verify_passwd(password, stored_hash)`. If `False` -> raises `ValueError("Invalid email or password")`.
    - Calls `token = jwt_create(user_id)`.
    - Returns `{"access_token": token, "user_id": user_id, "email": clean_email}`.
- **How It Connects:** Called by `src/handlers/auth_handler.py`. Calls `src/auth.py` and `src/repositories/user_repo.py`.
- **Failure & Edge Cases:** Raises `ValueError` for all validation/auth failures (note `login_user` intentionally returns the same message for unknown email and wrong password to avoid leaking which accounts exist; note also if `email` or `password` is `None` or non-string, `email.strip()` would raise `AttributeError`).

---

### 2.9 `src/services/expense_service.py`
- **Layer:** Service (Business Logic — Expenses).
- **Purpose:** Validates user IDs, expense IDs, and expense fields before calling `expenses_repo.py`, and converts missing rows (`None`) into `ValueError("Expense not found")`.
- **Key Functions & Signatures:**
  - `_validate_user_id(user_id: int) -> int`: rejects `bool` (remember in Python `isinstance(True, int)` is `True`!), non-`int`, or `<= 0` with `ValueError("Invalid user ID")`.
  - `_validate_expense_id(expense_id: int) -> int`: same check, raises `ValueError("Invalid expense ID")`.
  - `_validate_expense_fields(title: str, amount: float | int, category: str) -> tuple[str, float, str]`:
    - Strips `title`; raises `ValueError("Title is required")` if empty or non-string.
    - Rejects `bool` or non-`int|float` `amount` with `ValueError("Amount must be a number")`.
    - Converts `numeric_amount = float(amount)`; if `<= 0` raises `ValueError("Amount must be greater than 0")`.
    - Strips and lowercases `category`; raises `ValueError("Category is required")` if empty.
  - `create_user_expense(user_id: int, title: str, amount: float | int, category: str)` -> validates and calls `create_expense(...)`.
  - `list_user_expenses(user_id: int)` -> validates `user_id` and returns `get_expenses_by_user(valid_user_id)`.
  - `get_user_expense(user_id: int, expense_id: int)` -> calls `get_expense_by_id(...)`; if `None`, raises `ValueError("Expense not found")`.
  - `update_user_expense(user_id: int, expense_id: int, title: str, amount: float | int, category: str)` -> validates IDs & fields, calls `update_expense(...)`; if `None`, raises `ValueError("Expense not found")`.
  - `delete_user_expense(user_id: int, expense_id: int)` -> calls `delete_expense(...)`; if `not deleted`, raises `ValueError("Expense not found")`, else returns `True`.
- **How It Connects:** Called by `src/handlers/expense_handler.py`. Calls `src/repositories/expenses_repo.py`.
- **Failure & Edge Cases:** Raises `ValueError` for invalid IDs, invalid fields, or missing/unowned expenses. *(See Section 3 for the `expense_date` and `category` casing mismatches with `expenses_repo.py` and `schema.sql`.)*

---

### 2.10 `src/handlers/auth_handler.py`
- **Layer:** Handler (HTTP-to-Service Adapter — Auth).
- **Purpose:** Parses JSON `payload` dicts for `/auth/register` and `/auth/login` and converts results/errors into `(status_code, dict)` tuples.
- **Key Functions & Signatures:**
  - `handle_register(payload: dict) -> tuple[int, dict]`
    - If `not isinstance(payload, dict)` -> `(400, {"error": "Invalid JSON body"})`.
    - Extracts `email = payload.get("email", "")` and `password = payload.get("password", "")`.
    - Calls `register_user(email=email, password=password)`; catches `ValueError` -> `(400, {"error": str(exc)})`.
    - Unpacks `user` and returns `(201, {"user": {"id": user_id, "email": clean_email, "created_at": str(created_at) if created_at is not None else None}})`.
  - `handle_login(payload: dict) -> tuple[int, dict]`
    - If `not isinstance(payload, dict)` -> `(400, {"error": "Invalid JSON body"})`.
    - Extracts `email` and `password`, calls `login_user(email=email, password=password)`.
    - Catches `ValueError` -> `(401, {"error": str(exc)})`.
    - Returns `(200, result)`.
- **How It Connects:** Called by `src/router.py`. Calls `src/services/auth_service.py`.
- **Failure & Edge Cases:** Returns `400` for non-dict body or registration validation errors, `401` for login credential errors. *(Note: line 16 tries to unpack 4 values from `user` tuple when `user_repo.create_user` returns 3 values—see Section 3.)*

---

### 2.11 `src/handlers/expense_handler.py`
- **Layer:** Handler (HTTP-to-Service Adapter — Expenses).
- **Purpose:** Authenticates Bearer tokens from HTTP headers, extracts expense payload fields, invokes `expense_service.py`, and maps exceptions to `401`, `400`, or `404`.
- **Key Functions & Signatures:**
  - `_extract_user_id(headers: dict) -> int`
    - Reads `headers.get("Authorization") or headers.get("authorization") or ""`.
    - Requires `"Bearer "` prefix and non-empty token -> else raises `PermissionError`.
    - Calls `jwt_decode(token)` (imported on line 1 from `src.auth`).
    - Expects `payload.get("user_id")` (or `.user_id` attribute) to be a positive `int` (non-`bool`) -> else raises `PermissionError("Invalid token payload")`.
  - `handle_list_expenses(headers: dict) -> tuple[int, dict]` -> returns `(200, {"expenses": expenses})`.
  - `handle_create_expense(headers: dict, payload: dict) -> tuple[int, dict]` -> returns `(201, {"expense": created})`.
  - `handle_get_expense(headers: dict, expense_id: int) -> tuple[int, dict]` -> returns `(200, {"expense": expense})`.
  - `handle_update_expense(headers: dict, expense_id: int, payload: dict) -> tuple[int, dict]` -> returns `(200, {"expense": updated})`.
  - `handle_delete_expense(headers: dict, expense_id: int) -> tuple[int, dict]` -> returns `(200, {"deleted": True})`.
- **How It Connects:** Called by `src/router.py`. Calls `src/auth.py` and `src/services/expense_service.py`.
- **Failure & Edge Cases:**
  - `PermissionError` -> `401`.
  - `ValueError` -> `404` if `"not found" in str(exc).lower()`, otherwise `400`.
  - Non-dict `payload` on create/update -> `400`.

---

### 2.12 `src/router.py`
- **Layer:** Routing.
- **Purpose:** Maps `(method, path)` to the exact handler function and enforces path parameter types (`expense_id: int`) and allowed HTTP methods.
- **Key Function & Signature:**
  - `route_request(method: str, path: str, headers: dict | None = None, body: dict | None = None) -> tuple[int, dict]`
    - `clean_method = method.upper()`
    - `clean_path = path.split("?", 1)[0].rstrip("/") or "/"` (strips query string and trailing slash, preserving `"/"`).
    - `req_headers = headers or {}`, `req_body = body or {}`.
    - Dispatches:
      - `POST /auth/register` -> `handle_register(req_body)`
      - `POST /auth/login` -> `handle_login(req_body)`
      - `GET /expenses` -> `handle_list_expenses(req_headers)`
      - `POST /expenses` -> `handle_create_expense(req_headers, req_body)`
      - `GET /expenses/<id>` -> `handle_get_expense(req_headers, expense_id)`
      - `PUT /expenses/<id>` or `PATCH /expenses/<id>` -> `handle_update_expense(req_headers, expense_id, req_body)`
      - `DELETE /expenses/<id>` -> `handle_delete_expense(req_headers, expense_id)`
- **How It Connects:** Intended to be called by `src/server.py` (see Section 3). Calls `src/handlers/auth_handler.py` and `src/handlers/expense_handler.py`.
- **Failure & Edge Cases:**
  - Non-integer `<id>` (e.g., `/expenses/abc`) -> `400, {"error": "Expense ID must be an integer"}`.
  - Disallowed HTTP method on `/expenses` or `/expenses/<id>` -> `405, {"error": "Method not allowed"}`.
  - Unmatched path (including `/expenses/1/extra`) -> `404, {"error": "Route not found"}`.

---

### 2.13 `src/server.py`
- **Layer:** HTTP Transport Server.
- **Purpose:** Runs Python's built-in `ThreadingHTTPServer`, handles CORS headers and preflight `OPTIONS` requests, parses raw HTTP bodies as JSON, extracts JWT auth, dispatches to the router, and sends HTTP JSON responses.
- **Functions, Class & Attributes:**
  - `_cors_headers() -> dict[str, str]`: reads `CORS_ALLOW_ORIGIN` env var (default `"*"`), allows `GET, POST, PUT, PATCH, DELETE, OPTIONS` and `Content-Type, Authorization`.
  - `class ExpenseRequestHandler(BaseHTTPRequestHandler)`:
    - `protocol_version = "HTTP/1.1"` — enables HTTP/1.1 responses (requires sending `Content-Length`).
    - Inherited attributes from `BaseHTTPRequestHandler`: `self.path` (raw URL + query), `self.headers` (`HTTPMessage` case-insensitive header dict), `self.rfile` (input byte stream), `self.wfile` (output byte stream).
    - `_send_json(self, status_code: int, payload: object) -> None`: serializes JSON, writes status + `Content-Type: application/json; charset=utf-8` + `Content-Length` + CORS headers, writes bytes to `self.wfile`.
    - `_read_json_body(self) -> tuple[bool, object]`: reads `Content-Length` bytes and parses UTF-8 JSON (`{}` if no body / length 0).
    - `_extract_user_id(self) -> tuple[bool, int | str | None, str | None]`: parses `Authorization: Bearer <token>`, calls `decode_token(token)`, looks up `user_id` or `sub` in decoded dict.
    - `_dispatch(self, method: str) -> None`: orchestrates `urlparse` -> `_read_json_body()` -> `_extract_user_id()` -> `handle_request(...)` -> `_send_json(...)`, catching `ValueError` (`400`), `PermissionError` (`403`), `Exception` (`500`).
    - `do_OPTIONS`, `do_GET`, `do_POST`, `do_PUT`, `do_PATCH`, `do_DELETE`, `log_message`.
  - `main() -> None`: reads `HOST` (`"127.0.0.1"`) and `PORT` (`"8000"`), starts `ThreadingHTTPServer`, runs `server.serve_forever()`, handles `KeyboardInterrupt`, closes in `finally`.
- **Failure & Edge Cases:**
  - Malformed `Content-Length` or invalid UTF-8/JSON -> `400`.
  - Invalid `Authorization` header or token decode failure -> `401`.
  - Uncaught `ValueError` -> `400`; `PermissionError` -> `403`; any other `Exception` -> `500`.

---

## 3. Current Codebase Integration Gaps (Read Before Running!)

Because every file was inspected directly, here are the **6 exact mismatches** currently present across layers in the repository as written today. Knowing these explains why `python -m src.server` will not start or complete requests until aligned:

| # | Location | What Exists Right Now | Why It Breaks / Conflicts | How Layers Expect It |
| --- | --- | --- | --- | --- |
| 1 | `src/server.py` (lines 8–10, 60, 88–95) | Imports `decode_token` from `src.auth` and `handle_request` from `src.router`; calls `handle_request(method=..., path=..., query=..., body=..., user_id=..., headers=...)` (with `# TODO` comments). | `src/auth.py` defines `jwt_verify` (not `decode_token`), and `src/router.py` defines `route_request(method, path, headers=None, body=None)` (no `query` or `user_id` parameters). Fails with `ImportError` on startup. | Use `jwt_verify` and `route_request(method=method, path=path, headers=dict(self.headers), body=body_or_err)`. |
| 2 | `src/handlers/expense_handler.py` (lines 1, 20–23) | Imports `jwt_decode` from `src.auth` and requires `payload.get("user_id")` to be a positive `int`. | `src/auth.py` exports `jwt_verify` (not `jwt_decode`), `jwt_create` puts `"sub": str(user_id)` (a string, not `"user_id": int`), and `jwt_verify` raises `ValueError` (caught as `400` instead of `401`). | Import `jwt_verify`, read `sub` (`int(payload["sub"])`), and raise `PermissionError` on `ValueError`. |
| 3 | `src/handlers/auth_handler.py` (lines 16–21) | Unpacks `user_id, clean_email, _, created_at = user` when `user` is a `tuple`/`list`. | `user_repo.create_user()` returns a **3-tuple** `(id, email, created_at)` (`RETURNING id, email, created_at;`), raising `ValueError: not enough values to unpack (expected 4, got 3)` -> caught as `400`! | Unpack 3 items: `user_id, clean_email, created_at = user`. |
| 4 | `src/services/expense_service.py` (lines 57–62, 93–99) | `create_user_expense` and `update_user_expense` call `create_expense(...)` and `update_expense(...)` **without** `expense_date`. | `expenses_repo.create_expense` and `update_expense` require `expense_date` as a parameter, and `sql/schema.sql` has `expense_date DATE NOT NULL`. Raises `TypeError` -> `500`. | Accept, validate, and pass `expense_date` (`YYYY-MM-DD`) from handler -> service -> repo. |
| 5 | `src/services/expense_service.py` (line 38) vs `sql/schema.sql` (lines 13–23) | `_validate_expense_fields` converts `category` with `category.strip().lower()`. | `sql/schema.sql` has a `CHECK` constraint requiring TitleCase (`'Groceries'`, `'Leisure'`, `'Electronics'`, `'Utilities'`, `'Clothing'`, `'Health'`, `'Others'`). Lowercase `'groceries'` triggers a PostgreSQL `CheckViolation` -> `500`. | Validate against the 7 allowed categories and normalize to TitleCase (or `.capitalize()`). |
| 6 | `src/repositories/expenses_repo.py` + `src/server.py` (`_send_json`) | `expenses_repo` returns raw `tuple` rows containing `Decimal` (`NUMERIC(10, 2)`), `datetime.date` (`DATE`), and `datetime.datetime` (`TIMESTAMPTZ`). | `json.dumps(payload)` in `_send_json` raises `TypeError: Object of type Decimal is not JSON serializable` (or `date`/`datetime`) -> `500`. | Convert repository tuples into JSON-friendly dicts (`float`/`str` or ISO-8601 strings) before returning. |

---

## 4. End-to-End Concrete Request Traces (Real JSON Examples)

> **Route Path Note:** The actual route paths implemented in `src/router.py` are `/auth/register` and `/auth/login` (not `/register` and `/login`), plus `/expenses` and `/expenses/<id>`.

### Flow A: `POST /auth/register` & `POST /auth/login`

#### Step A1 — `POST /auth/register`

**HTTP Request:**
```http
POST /auth/register HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Content-Length: 52

{"email": "  Ali@Example.com ", "password": "secret123"}
```

**Line-by-Line Trace:**
1. `server.py`: `ExpenseRequestHandler.do_POST()` -> `_dispatch("POST")` -> `_read_json_body()` reads 52 bytes and decodes JSON to `{"email": "  Ali@Example.com ", "password": "secret123"}`.
2. `server.py`: `_extract_user_id()` sees no `Authorization` header -> returns `(True, None, None)` (allowed for public auth routes).
3. `router.py`: `route_request("POST", "/auth/register", headers, body)` matches `clean_method == "POST" and clean_path == "/auth/register"` -> calls `handle_register(req_body)`.
4. `auth_handler.py`: `handle_register(payload)` checks `isinstance(payload, dict)`, pulls `email` and `password`, calls `register_user(email="  Ali@Example.com ", password="secret123")`.
5. `auth_service.py`: `register_user`:
   - `clean_email = email.strip().lower()` -> `"ali@example.com"`.
   - Validates `"@" in clean_email`, `local_part = "ali"`, `"." in "example.com"`, `len("secret123") >= 6`.
   - Calls `get_user_by_email("ali@example.com")` -> `user_repo.py` opens `get_connection()` and runs `SELECT id, email, password_hash, created_at FROM users WHERE email = %s;` -> returns `None`.
   - Calls `hash_passwd("secret123")` (`src/auth.py`) -> returns bcrypt hash like `"$2b$12$..."`.
   - Calls `create_user("ali@example.com", passwd_hash)` (`src/repositories/user_repo.py`) -> runs `INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id, email, created_at;` -> `get_connection()` commits -> returns `(1, "ali@example.com", datetime(...))`.
6. `auth_handler.py`: builds `201` response *(once 3-tuple unpacking on line 16 is aligned with `user_repo.create_user`)*:
```json
{
  "user": {
    "id": 1,
    "email": "ali@example.com",
    "created_at": "2026-12-05 16:45:00+00:00"
  }
}
```

#### Step A2 — `POST /auth/login`

**HTTP Request:**
```http
POST /auth/login HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json

{"email": "ali@example.com", "password": "secret123"}
```

**Line-by-Line Trace:**
1. `router.py`: `route_request("POST", "/auth/login", headers, body)` -> `handle_login(req_body)`.
2. `auth_handler.py`: calls `login_user(email="ali@example.com", password="secret123")`.
3. `auth_service.py`:
   - `clean_email = "ali@example.com"`.
   - `get_user_by_email("ali@example.com")` -> returns `(1, "ali@example.com", "$2b$12$...", datetime(...))`.
   - Unpacks `user_id, _, stored_hash, _ = user`.
   - Calls `verify_passwd("secret123", stored_hash)` (`src/auth.py` -> `bcrypt.checkpw`) -> `True`.
   - Calls `jwt_create(1)` (`src/auth.py`) -> signs `{"sub": "1", "iat": ..., "exp": ...}` with `jwt_secret` (`HS256`, 30-min expiry).
   - Returns `{"access_token": "<jwt>", "user_id": 1, "email": "ali@example.com"}`.
4. `auth_handler.py` -> `server.py`: sends **`200 OK`**:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user_id": 1,
  "email": "ali@example.com"
}
```
*(Wrong password or unknown email raises `ValueError("Invalid email or password")` -> `handle_login` returns **`401 Unauthorized`**.)*

---

### Flow B: `POST /expenses` (Authenticated Request)

**HTTP Request:**
```http
POST /expenses HTTP/1.1
Host: 127.0.0.1:8000
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "title": "Weekly Supermarket",
  "amount": 42.50,
  "category": "Groceries",
  "expense_date": "2026-12-05"
}
```

**Line-by-Line Trace:**
1. `server.py`: `_dispatch("POST")` parses JSON body (`_read_json_body`) and verifies the `Authorization: Bearer <token>` header (`_extract_user_id`). Bad JSON -> `400`; bad/expired token -> `401`.
2. `router.py`: `route_request("POST", "/expenses", req_headers, req_body)` -> `handle_create_expense(req_headers, req_body)`.
3. `expense_handler.py`:
   - Verifies `isinstance(payload, dict)`.
   - Calls `_extract_user_id(headers)` to get `user_id = 1` *(subject to Gap #2 in Section 3)*.
   - Calls `create_user_expense(user_id=1, title="Weekly Supermarket", amount=42.50, category="Groceries")`.
4. `expense_service.py`:
   - `_validate_user_id(1)` -> `1`.
   - `_validate_expense_fields(...)` -> `("Weekly Supermarket", 42.5, "groceries")` *(note Gap #4 missing `expense_date` and Gap #5 lowercasing `"groceries"` vs `'Groceries'` CHECK constraint)*.
   - Calls `create_expense(...)` in `src/repositories/expenses_repo.py`.
5. `expenses_repo.py` + `db.py`:
   - `with get_connection() as conn:` opens `psycopg` connection.
   - Executes `INSERT INTO expenses(user_id, title, amount, category, expense_date) VALUES (%s, %s, %s, %s,%s) RETURNING id, user_id, title, amount, category, expense_date, created_at;`.
   - `get_connection()` commits on exit and closes connection.
6. `expense_handler.py` -> `server.py`: returns **`201 Created`** (once `Decimal`/`date` serialization in Gap #6 is handled):
```json
{
  "expense": {
    "id": 10,
    "user_id": 1,
    "title": "Weekly Supermarket",
    "amount": 42.50,
    "category": "Groceries",
    "expense_date": "2026-12-05",
    "created_at": "2026-12-05T16:50:00+00:00"
  }
}
```

---

### Flow C: `PUT /expenses/<id>` and `DELETE /expenses/<id>` (Ownership & Missing/Unauthorized Handling)

#### `PUT /expenses/10` (or `PATCH /expenses/10`)

**HTTP Request:**
```http
PUT /expenses/10 HTTP/1.1
Host: 127.0.0.1:8000
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
Content-Type: application/json

{
  "title": "Updated Groceries",
  "amount": 55.00,
  "category": "Groceries",
  "expense_date": "2026-12-05"
}
```

**Line-by-Line Trace:**
1. `router.py`: `clean_path` starts with `"/expenses/"`. Splits `parts = ["expenses", "10"]`.
   - If `parts[1]` is `"abc"` -> `int("abc")` raises `ValueError` -> **`400`** `{"error": "Expense ID must be an integer"}`.
   - Matches `clean_method == "PUT" or clean_method == "PATCH"` -> calls `handle_update_expense(req_headers, 10, req_body)`.
2. `expense_handler.py`: extracts `user_id` (missing/bad Bearer token -> **`401`**), calls `update_user_expense(...)`.
3. `expense_service.py`: validates `user_id`, `expense_id`, and fields (invalid fields -> `ValueError` -> **`400`**), calls `expenses_repo.update_expense(...)`.
4. `expenses_repo.py`: executes `UPDATE expenses SET ... WHERE id = %s AND user_id = %s RETURNING ...`.
   - **Ownership check happens directly in the `WHERE` clause:** if expense `10` does not exist OR belongs to `user_id = 2` (not `1`), Postgres updates 0 rows and `cur.fetchone()` returns `None`.
5. `expense_service.py`: `if updated is None: raise ValueError("Expense not found")`.
6. `expense_handler.py`: checks `"not found" in str(exc).lower()` -> returns **`404 Not Found`** `{"error": "Expense not found"}` (prevents leaking whether another user owns that ID). On success, returns **`200 OK`**.

#### `DELETE /expenses/10`
1. `router.py` parses `expense_id = 10`, matches `clean_method == "DELETE"` -> `handle_delete_expense(req_headers, 10)`.
2. `expense_handler.py` extracts `user_id` (`401` if invalid), calls `delete_user_expense(user_id=1, expense_id=10)`.
3. `expenses_repo.py` executes `DELETE FROM expenses WHERE  id = %s AND user_id = %s  RETURNING id;`.
4. If `None`, service raises `ValueError("Expense not found")` -> handler returns **`404 Not Found`**.
5. If deleted, service returns `True` -> handler returns **`200 OK`**:
```json
{
  "deleted": true
}
```

---

## 5. Configuration, Database Schema & Local Runbook

### Entity-Relationship Diagram (Generated from `sql/schema.sql`)

![PostgreSQL Database Schema ERD](./docs/diagrams/03_db_schema_erd.png)

```mermaid
erDiagram
    users ||--o{ expenses : "owns (ON DELETE CASCADE)"
    users {
        SERIAL id PK
        VARCHAR_255 email UK "NOT NULL"
        TEXT password_hash "NOT NULL"
        TIMESTAMPTZ created_at "NOT NULL DEFAULT NOW()"
    }
    expenses {
        SERIAL id PK
        INTEGER user_id FK "NOT NULL REFERENCES users(id)"
        VARCHAR_255 title "NOT NULL"
        NUMERIC_10_2 amount "NOT NULL CHECK (amount > 0)"
        VARCHAR_50 category "NOT NULL CHECK IN 7 values"
        DATE expense_date "NOT NULL"
        TIMESTAMPTZ created_at "NOT NULL DEFAULT NOW()"
    }
```

### Configuration & `.env` Loading (`src/config.py` & `src/server.py`)

| Variable | Loaded In | Required? | Default | Purpose |
| --- | --- | --- | --- | --- |
| `DATABASE_URL` | `src/config.py` | **Yes** (`RuntimeError` if missing) | None | PostgreSQL DSN, e.g. `postgresql://postgres:postgres@localhost:5432/expense_tracker` |
| `JWT_SECRET` | `src/config.py` | **Yes** (`RuntimeError` if missing) | None | Secret HMAC key used by `jwt.encode` / `jwt.decode` (`HS256`) |
| `HOST` | `src/server.py` | No | `"127.0.0.1"` | Bind address for `ThreadingHTTPServer` |
| `PORT` | `src/server.py` | No | `"8000"` | TCP port for `ThreadingHTTPServer` |
| `CORS_ALLOW_ORIGIN` | `src/server.py` | No | `"*"` | Value sent in `Access-Control-Allow-Origin` header |

### Schema-to-Repository Mapping

| Table & Column (`sql/schema.sql`) | `user_repo.py` | `expenses_repo.py` |
| --- | --- | --- |
| `users.id` | `RETURNING id, ...` / `WHERE id = %s` | Referenced by `expenses.user_id` |
| `users.email` | `INSERT` / `WHERE email = %s` | — |
| `users.password_hash` | `INSERT` / `SELECT` | — |
| `users.created_at` | `RETURNING` / `SELECT` | — |
| `expenses.id` | — | `RETURNING id` / `WHERE id = %s` |
| `expenses.user_id` | — | `INSERT` / `WHERE user_id = %s` / `AND user_id = %s` |
| `expenses.title`, `amount`, `category`, `expense_date` | — | `INSERT` / `SELECT` / `UPDATE SET ...` |
| `expenses.created_at` | — | `RETURNING` / `SELECT` |

### Local Runbook (Exact Terminal Commands)

Run all commands inside `/home/muslimbek/Desktop/Soft_Landing/exp_tracker_webapp/backend`:

```bash
# 1. Install dependencies from pyproject.toml / uv.lock
uv sync

# 2. Create PostgreSQL database and apply sql/schema.sql
createdb expense_tracker
psql "$DATABASE_URL" -f sql/schema.sql

# 3. Start the HTTP server (note: resolve Section 3 wiring TODOs before running live)
uv run python -m src.server
```

#### Smoke Tests (`curl`)

```bash
# Register a user
curl -i -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"ali@example.com","password":"secret123"}'

# Login and grab JWT
curl -i -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"ali@example.com","password":"secret123"}'

# Create an expense (replace <TOKEN> with access_token from login)
curl -i -X POST http://127.0.0.1:8000/expenses \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Coffee","amount":4.5,"category":"Groceries","expense_date":"2026-12-05"}'

# List expenses
curl -i http://127.0.0.1:8000/expenses \
  -H "Authorization: Bearer <TOKEN>"

# Update expense #1
curl -i -X PUT http://127.0.0.1:8000/expenses/1 \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Coffee Beans","amount":12.0,"category":"Groceries","expense_date":"2026-12-05"}'

# Delete expense #1
curl -i -X DELETE http://127.0.0.1:8000/expenses/1 \
  -H "Authorization: Bearer <TOKEN>"
```

#### Tests & Static Checks

```bash
# Run pytest (note: tests/ directory is currently empty)
uv run pytest

# Optional lint & type check configured in pyproject.toml
uv run ruff check src
uv run pyright src
```
