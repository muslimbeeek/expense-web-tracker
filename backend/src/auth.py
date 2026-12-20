from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from src.config import jwt_secret


def hash_passwd(password: str) -> str:
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_passwd(plain_passwd: str, hashed_passwd: str) -> bool:
    plain_bytes = plain_passwd.encode("utf-8")
    hashed_bytes = hashed_passwd.encode("utf-8")
    return bcrypt.checkpw(plain_bytes, hashed_bytes)


def jwt_create(user_id: int, expires_minutes: int = 30) -> str:
    if not jwt_secret:
        raise RuntimeError("JWT_SECRET is not set")
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=expires_minutes)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(payload, jwt_secret, algorithm="HS256")


def jwt_verify(token: str) -> dict:
    if not jwt_secret:
        raise RuntimeError("JWT_SECRET is not set")
    try:
        return jwt.decode(token, jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid or expired token") from exc
