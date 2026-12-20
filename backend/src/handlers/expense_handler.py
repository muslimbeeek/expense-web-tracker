import logging

from src.auth import jwt_verify
from src.services.expense_service import (
    create_user_expense,
    delete_user_expense,
    get_user_expense,
    list_user_expenses,
    update_user_expense,
)

logger = logging.getLogger(__name__)


def _extract_user_id(headers: dict) -> int:
    auth_header = headers.get("Authorization") or headers.get("authorization") or ""
    if not isinstance(auth_header, str) or not auth_header.startswith("Bearer "):
        raise PermissionError("Missing or invalid Bearer token")

    token = auth_header.removeprefix("Bearer ").strip()
    if not token:
        raise PermissionError("Missing token")

    try:
        payload = jwt_verify(token)
    except ValueError as exc:
        logger.warning("JWT verification failed: %s", exc)
        raise PermissionError(str(exc)) from exc

    raw_sub = payload.get("sub") if payload.get("sub") is not None else payload.get("user_id")
    if isinstance(raw_sub, bool):
        raise PermissionError("Invalid token payload")

    try:
        user_id = int(raw_sub) if raw_sub is not None else 0
    except (TypeError, ValueError) as exc:
        raise PermissionError("Invalid token payload") from exc

    if user_id <= 0:
        raise PermissionError("Invalid token payload")

    return user_id


def handle_list_expenses(headers: dict, query: dict | None = None) -> tuple[int, dict]:
    q = query or {}
    period = q.get("period")
    start_date = q.get("start_date") or q.get("start")
    end_date = q.get("end_date") or q.get("end")
    try:
        user_id = _extract_user_id(headers)
        expenses = list_user_expenses(
            user_id=user_id,
            period=period if isinstance(period, str) else None,
            start_date=start_date if isinstance(start_date, str) else None,
            end_date=end_date if isinstance(end_date, str) else None,
        )
    except PermissionError as exc:
        logger.warning("Unauthorized GET /expenses: %s", exc)
        return 401, {"error": str(exc)}
    except (ValueError, TypeError) as exc:
        logger.warning("Invalid GET /expenses query: %s", exc)
        return 400, {"error": str(exc)}

    return 200, {"expenses": expenses}


def handle_create_expense(headers: dict, payload: dict) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Invalid JSON body"}

    try:
        user_id = _extract_user_id(headers)
        created = create_user_expense(
            user_id=user_id,
            title=payload.get("title", ""),
            amount=payload.get("amount"),
            category=payload.get("category", ""),
            expense_date=payload.get("expense_date"),
        )
    except PermissionError as exc:
        logger.warning("Unauthorized POST /expenses: %s", exc)
        return 401, {"error": str(exc)}
    except (ValueError, TypeError) as exc:
        logger.warning("Invalid POST /expenses payload: %s", exc)
        return 400, {"error": str(exc)}

    return 201, {"expense": created}


def handle_get_expense(headers: dict, expense_id: int) -> tuple[int, dict]:
    try:
        user_id = _extract_user_id(headers)
        expense = get_user_expense(user_id=user_id, expense_id=expense_id)
    except PermissionError as exc:
        logger.warning("Unauthorized GET /expenses/%s: %s", expense_id, exc)
        return 401, {"error": str(exc)}
    except (ValueError, TypeError) as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        logger.warning("GET /expenses/%s -> %d: %s", expense_id, status, exc)
        return status, {"error": str(exc)}

    return 200, {"expense": expense}


def handle_update_expense(headers: dict, expense_id: int, payload: dict) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Invalid JSON body"}

    try:
        user_id = _extract_user_id(headers)
        updated = update_user_expense(
            user_id=user_id,
            expense_id=expense_id,
            title=payload.get("title", ""),
            amount=payload.get("amount"),
            category=payload.get("category", ""),
            expense_date=payload.get("expense_date"),
        )
    except PermissionError as exc:
        logger.warning("Unauthorized PUT /expenses/%s: %s", expense_id, exc)
        return 401, {"error": str(exc)}
    except (ValueError, TypeError) as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        logger.warning("PUT /expenses/%s -> %d: %s", expense_id, status, exc)
        return status, {"error": str(exc)}

    return 200, {"expense": updated}


def handle_delete_expense(headers: dict, expense_id: int) -> tuple[int, dict]:
    try:
        user_id = _extract_user_id(headers)
        delete_user_expense(user_id=user_id, expense_id=expense_id)
    except PermissionError as exc:
        logger.warning("Unauthorized DELETE /expenses/%s: %s", expense_id, exc)
        return 401, {"error": str(exc)}
    except (ValueError, TypeError) as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        logger.warning("DELETE /expenses/%s -> %d: %s", expense_id, status, exc)
        return status, {"error": str(exc)}

    return 200, {"deleted": True}
