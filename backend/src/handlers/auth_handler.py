import logging

from src.services.auth_service import login_user, register_user

logger = logging.getLogger(__name__)


def handle_register(payload: dict) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Invalid JSON body"}

    email = payload.get("email", "")
    password = payload.get("password", "")

    try:
        user = register_user(email=email, password=password)
    except ValueError as exc:
        logger.warning("Registration rejected: %s", exc)
        return 400, {"error": str(exc)}

    if user is None:
        logger.error("register_user returned None")
        return 500, {"error": "Failed to create user"}

    if isinstance(user, (tuple, list)):
        user_id, clean_email, created_at = user
    else:
        user_id = user.get("id")
        clean_email = user.get("email")
        created_at = user.get("created_at")

    created_str = created_at.isoformat() if hasattr(created_at, "isoformat") else (
        str(created_at) if created_at is not None else None
    )
    logger.info("User registered user_id=%s", user_id)
    return 201, {
        "user": {
            "id": user_id,
            "email": clean_email,
            "created_at": created_str,
        }
    }


def handle_login(payload: dict) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Invalid JSON body"}

    email = payload.get("email", "")
    password = payload.get("password", "")

    try:
        result = login_user(email=email, password=password)
    except ValueError as exc:
        logger.warning("Login failed: %s", exc)
        return 401, {"error": str(exc)}

    logger.info("User login succeeded user_id=%s", result.get("user_id"))
    return 200, result
