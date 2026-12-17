from src.db import get_connection


def create_user(email: str, passwd_hash: str):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id, email, created_at;",
            (email, passwd_hash),
        )
        return cur.fetchone()


def get_user_by_email(email: str):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, email, password_hash, created_at FROM users WHERE email = %s;",
            (email,),
        )
        return cur.fetchone()


def get_user_by_id(user_id: int):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, email, password_hash, created_at FROM users WHERE id = %s;",
            (user_id,),
        )
        return cur.fetchone()
