from contextlib import contextmanager

import psycopg

from src.config import database_url


@contextmanager
def get_connection():
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")
    conn = psycopg.connect(database_url)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
