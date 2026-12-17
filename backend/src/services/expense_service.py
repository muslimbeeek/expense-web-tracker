from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from src.repositories.expenses_repo import (
    create_expense,
    delete_expense,
    get_expense_by_id,
    get_expenses_by_user,
    update_expense,
)

DEFAULT_TZ = ZoneInfo("Asia/Tashkent")

ALLOWED_CATEGORIES: dict[str, str] = {
    "groceries": "Groceries",
    "leisure": "Leisure",
    "electronics": "Electronics",
    "utilities": "Utilities",
    "clothing": "Clothing",
    "health": "Health",
    "others": "Others",
}

PERIOD_DAYS: dict[str, int] = {
    "week": 7,
    "past_week": 7,
    "month": 30,
    "past_month": 30,
    "3months": 90,
    "3_months": 90,
    "past_3_months": 90,
}


def _validate_positive_int(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"Invalid {label}")
    return value


def _parse_iso_date(raw_date: object, field_name: str = "Expense date") -> date:
    if isinstance(raw_date, datetime):
        return raw_date.date()
    if isinstance(raw_date, date):
        return raw_date
    if not isinstance(raw_date, str) or not raw_date.strip():
        raise ValueError(f"{field_name} is required")
    try:
        return date.fromisoformat(raw_date.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format") from exc


def _validate_expense_fields(
    title: object,
    amount: object,
    category: object,
    expense_date: object,
) -> tuple[str, float, str, date]:
    clean_title = title.strip() if isinstance(title, str) else ""
    if not clean_title:
        raise ValueError("Title is required")

    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise TypeError("Amount must be a number")

    numeric_amount = float(amount)
    if numeric_amount <= 0:
        raise ValueError("Amount must be greater than 0")

    raw_cat = category.strip().lower() if isinstance(category, str) else ""
    if not raw_cat:
        raise ValueError("Category is required")
    clean_category = ALLOWED_CATEGORIES.get(raw_cat)
    if clean_category is None:
        valid = ", ".join(ALLOWED_CATEGORIES.values())
        raise ValueError(f"Category must be one of: {valid}")

    parsed_date = _parse_iso_date(expense_date, "Expense date")
    return clean_title, numeric_amount, clean_category, parsed_date


def _resolve_date_range(
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[date | None, date | None]:
    if period:
        clean_period = period.strip().lower()
        if clean_period in PERIOD_DAYS:
            today = datetime.now(DEFAULT_TZ).date()
            return today - timedelta(days=PERIOD_DAYS[clean_period]), today
        if clean_period != "custom":
            raise ValueError("Invalid filter period")

    parsed_start = _parse_iso_date(start_date, "Start date") if start_date else None
    parsed_end = _parse_iso_date(end_date, "End date") if end_date else None
    if parsed_start and parsed_end and parsed_start > parsed_end:
        raise ValueError("Start date cannot be after end date")
    return parsed_start, parsed_end


def _serialize_expense(row: tuple | dict) -> dict:
    if isinstance(row, dict):
        return row
    exp_id, user_id, title, amount, category, exp_date, created_at = row
    return {
        "id": exp_id,
        "user_id": user_id,
        "title": title,
        "amount": float(amount) if isinstance(amount, Decimal) else amount,
        "category": category,
        "expense_date": exp_date.isoformat() if hasattr(exp_date, "isoformat") else str(exp_date),
        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at),
    }


def create_user_expense(
    user_id: int,
    title: object,
    amount: object,
    category: object,
    expense_date: object,
) -> dict:
    valid_user_id = _validate_positive_int(user_id, "user ID")
    clean_title, numeric_amount, clean_category, parsed_date = _validate_expense_fields(
        title=title,
        amount=amount,
        category=category,
        expense_date=expense_date,
    )
    created = create_expense(
        user_id=valid_user_id,
        title=clean_title,
        amount=numeric_amount,
        category=clean_category,
        expense_date=parsed_date,
    )
    if created is None:
        raise ValueError("Failed to create expense")
    return _serialize_expense(created)


def list_user_expenses(
    user_id: int,
    period: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict]:
    valid_user_id = _validate_positive_int(user_id, "user ID")
    parsed_start, parsed_end = _resolve_date_range(
        period=period,
        start_date=start_date,
        end_date=end_date,
    )
    rows = get_expenses_by_user(valid_user_id, start_date=parsed_start, end_date=parsed_end)
    return [_serialize_expense(row) for row in rows]


def get_user_expense(user_id: int, expense_id: int) -> dict:
    valid_user_id = _validate_positive_int(user_id, "user ID")
    valid_expense_id = _validate_positive_int(expense_id, "expense ID")
    expense = get_expense_by_id(valid_expense_id, valid_user_id)
    if expense is None:
        raise ValueError("Expense not found")
    return _serialize_expense(expense)


def update_user_expense(
    user_id: int,
    expense_id: int,
    title: object,
    amount: object,
    category: object,
    expense_date: object,
) -> dict:
    valid_user_id = _validate_positive_int(user_id, "user ID")
    valid_expense_id = _validate_positive_int(expense_id, "expense ID")
    clean_title, numeric_amount, clean_category, parsed_date = _validate_expense_fields(
        title=title,
        amount=amount,
        category=category,
        expense_date=expense_date,
    )
    updated = update_expense(
        expense_id=valid_expense_id,
        user_id=valid_user_id,
        title=clean_title,
        amount=numeric_amount,
        category=clean_category,
        expense_date=parsed_date,
    )
    if updated is None:
        raise ValueError("Expense not found")
    return _serialize_expense(updated)


def delete_user_expense(user_id: int, expense_id: int) -> bool:
    valid_user_id = _validate_positive_int(user_id, "user ID")
    valid_expense_id = _validate_positive_int(expense_id, "expense ID")
    deleted = delete_expense(valid_expense_id, valid_user_id)
    if not deleted:
        raise ValueError("Expense not found")
    return True
