import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

database_url = os.getenv("DATABASE_URL")
jwt_secret = os.getenv("JWT_SECRET")
log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO"

if not database_url:
    raise RuntimeError("Missing DATABASE_URL")
if not jwt_secret:
    raise RuntimeError("Missing JWT_SECRET")