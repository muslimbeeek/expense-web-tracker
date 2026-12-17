from datetime import date

from src.db import get_connection


def create_expense(
    user_id: int,
    title: str,
    amount: float,
    category: str,
    expense_date: date,
):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO expenses (user_id, title, amount, category, expense_date)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, user_id, title, amount, category, expense_date, created_at;
            """,
            (user_id, title, amount, category, expense_date),
        )
        return cur.fetchone()


def get_expenses_by_user(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, user_id, title, amount, category, expense_date, created_at
            FROM expenses
            WHERE user_id = %s
              AND (%s::date IS NULL OR expense_date >= %s::date)
              AND (%s::date IS NULL OR expense_date <= %s::date)
            ORDER BY expense_date DESC, id DESC;
            """,
            (user_id, start_date, start_date, end_date, end_date),
        )
        return cur.fetchall()


def get_expense_by_id(expense_id: int, user_id: int):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, user_id, title, amount, category, expense_date, created_at
            FROM expenses
            WHERE id = %s AND user_id = %s;
            """,
            (expense_id, user_id),
        )
        return cur.fetchone()


def delete_expense(expense_id: int, user_id: int):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM expenses WHERE id = %s AND user_id = %s RETURNING id;",
            (expense_id, user_id),
        )
        return cur.fetchone()


def update_expense(
    expense_id: int,
    user_id: int,
    title: str,
    amount: float,
    category: str,
    expense_date: date,
):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE expenses
            SET title = %s, amount = %s, category = %s, expense_date = %s
            WHERE id = %s AND user_id = %s
            RETURNING id, user_id, title, amount, category, expense_date, created_at;
            """,
            (title, amount, category, expense_date, expense_id, user_id),
        )
        return cur.fetchone()
