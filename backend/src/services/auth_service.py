import psycopg

from src.auth import hash_passwd, jwt_create, verify_passwd
from src.repositories.user_repo import create_user, get_user_by_email


def register_user(email: object, password: object):
    clean_email = email.strip().lower() if isinstance(email, str) else ""
    if not clean_email or "@" not in clean_email:
        raise ValueError("Invalid email")

    local_part, _, domain_part = clean_email.partition("@")
    if not local_part or "." not in domain_part:
        raise ValueError("Invalid email")

    if not isinstance(password, str) or len(password) < 6:
        raise ValueError("Password must be at least 6 characters")

    existing_user = get_user_by_email(clean_email)
    if existing_user is not None:
        raise ValueError("Email already registered")

    passwd_hash = hash_passwd(password)
    try:
        return create_user(clean_email, passwd_hash)
    except psycopg.errors.UniqueViolation as exc:
        raise ValueError("Email already registered") from exc


def login_user(email: object, password: object) -> dict:
    clean_email = email.strip().lower() if isinstance(email, str) else ""
    if not clean_email or not isinstance(password, str) or not password:
        raise ValueError("Invalid email or password")

    user = get_user_by_email(clean_email)
    if user is None:
        raise ValueError("Invalid email or password")

    user_id, _, stored_hash, _ = user
    if not verify_passwd(password, stored_hash):
        raise ValueError("Invalid email or password")

    token = jwt_create(user_id)
    return {"access_token": token, "user_id": user_id, "email": clean_email}
