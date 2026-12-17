from urllib.parse import parse_qs

from src.handlers.auth_handler import handle_login, handle_register
from src.handlers.expense_handler import (
    handle_create_expense,
    handle_delete_expense,
    handle_get_expense,
    handle_list_expenses,
    handle_update_expense,
)


def _extract_query(path: str, query: dict | None) -> dict:
    if query is not None:
        return query
    if "?" not in path:
        return {}
    raw_qs = path.split("?", 1)[1]
    return {k: v[0] if len(v) == 1 else v for k, v in parse_qs(raw_qs).items()}


def route_request(
    method: str,
    path: str,
    headers: dict | None = None,
    body: dict | None = None,
    query: dict | None = None,
) -> tuple[int, dict]:
    clean_method = method.upper()
    clean_path = path.split("?", 1)[0].rstrip("/") or "/"
    req_headers = headers or {}
    req_body = body or {}
    req_query = _extract_query(path, query)

    if clean_method == "POST" and clean_path == "/auth/register":
        return handle_register(req_body)

    if clean_method == "POST" and clean_path == "/auth/login":
        return handle_login(req_body)

    if clean_path == "/expenses":
        if clean_method == "GET":
            return handle_list_expenses(req_headers, req_query)
        if clean_method == "POST":
            return handle_create_expense(req_headers, req_body)
        return 405, {"error": "Method not allowed"}

    if clean_path.startswith("/expenses/"):
        parts = clean_path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == "expenses":
            try:
                expense_id = int(parts[1])
            except ValueError:
                return 400, {"error": "Expense ID must be an integer"}

            if clean_method == "GET":
                return handle_get_expense(req_headers, expense_id)
            if clean_method in ("PUT", "PATCH"):
                return handle_update_expense(req_headers, expense_id, req_body)
            if clean_method == "DELETE":
                return handle_delete_expense(req_headers, expense_id)
            return 405, {"error": "Method not allowed"}

    return 404, {"error": "Route not found"}
