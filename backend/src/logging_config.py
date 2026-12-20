from __future__ import annotations

import logging
import re
import sys
from contextvars import ContextVar
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from zoneinfo import ZoneInfo

from src.config import BASE_DIR
from src.config import log_level as configured_log_level

DEFAULT_TZ = ZoneInfo("Asia/Tashkent")
_HANDLER_MARKER = "_expense_tracker_handler"
_request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(postgres(?:ql)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE), r"\1[REDACTED]\3"),
    (
        re.compile(
            r'(["\']?(?:password|passwd|jwt_secret|access_token|secret)["\']?\s*[:=]\s*["\']?)([^"\',\s}]+)',
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
)


def set_request_id(request_id: str) -> None:
    """Bind the current request ID to the active context."""
    _request_id_var.set(request_id)


def get_request_id() -> str:
    """Return the active request ID for the current context."""
    return _request_id_var.get()


def redact_secrets(text: str) -> str:
    """Mask tokens, passwords, and DB credentials in log strings."""
    masked = text
    for pattern, replacement in _REDACTION_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_var.get()
        return True


class _RedactingTashkentFormatter(logging.Formatter):
    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        dt = datetime.fromtimestamp(record.created, tz=DEFAULT_TZ)
        if datefmt:
            return dt.strftime(datefmt)
        return dt.isoformat(timespec="seconds")

    def format(self, record: logging.LogRecord) -> str:
        return redact_secrets(super().format(record))


def configure_logging(
    level_name: str | None = None,
    log_dir: Path | None = None,
) -> logging.Logger:
    """Configure console and rotating file logging with secret redaction."""
    resolved_name = (level_name or configured_log_level or "INFO").strip().upper()
    resolved_level = getattr(logging, resolved_name, logging.INFO)
    if not isinstance(resolved_level, int):
        resolved_level = logging.INFO

    target_dir = log_dir or (BASE_DIR / "logs")
    target_dir.mkdir(parents=True, exist_ok=True)
    log_path = target_dir / "app.log"

    formatter = _RedactingTashkentFormatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | [%(request_id)s] %(message)s"
    )
    req_filter = _RequestIdFilter()

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(resolved_level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(req_filter)
    setattr(console_handler, _HANDLER_MARKER, True)

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(resolved_level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(req_filter)
    setattr(file_handler, _HANDLER_MARKER, True)

    root_logger = logging.getLogger()
    for existing in list(root_logger.handlers):
        if getattr(existing, _HANDLER_MARKER, False):
            root_logger.removeHandler(existing)
            existing.close()

    root_logger.setLevel(resolved_level)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    return logging.getLogger("src")
