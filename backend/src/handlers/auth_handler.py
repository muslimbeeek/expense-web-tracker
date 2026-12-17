from src.services.auth_service import login_user, register_user


def handle_register(payload: dict) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Invalid JSON body"}

    email = payload.get("email", "")
    password = payload.get("password", "")

    try:
        user = register_user(email=email, password=password)
    except ValueError as exc:
        return 400, {"error": str(exc)}

    if user is None:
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
        return 401, {"error": str(exc)}

    return 200, result
