from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode

from loguru import logger as _logger

from app.core.config import settings


logger = _logger
_configured = False
REDACTED = "***"
SENSITIVE_EXACT_KEYS = {
    "access_key",
    "access_key_id",
    "access_key_secret",
    "access_token",
    "authorization",
    "client_secret",
    "cookie",
    "password",
    "refresh_token",
    "secret",
    "secret_key",
    "set_cookie",
    "token",
}
SENSITIVE_KEY_PARTS = ("password", "secret", "token", "authorization", "cookie")
SENSITIVE_QUERY_KEYS = SENSITIVE_EXACT_KEYS | {"code"}


class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        logging_file = Path(logging.__file__).resolve()
        current_file = Path(__file__).resolve()
        while frame and Path(frame.f_code.co_filename).resolve() in {logging_file, current_file}:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    debug_logging = settings.scene_map_log_level.upper() == "DEBUG"
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.scene_map_log_level.upper(),
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
            "{name}:{function}:{line} | {message} | {extra}"
        ),
        backtrace=debug_logging,
        diagnose=debug_logging,
        enqueue=False,
    )
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        logging.getLogger(logger_name).handlers = [InterceptHandler()]
        logging.getLogger(logger_name).propagate = False
    for logger_name in ("uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    for logger_name in ("urllib3", "clickhouse_connect"):
        logging.getLogger(logger_name).setLevel(logging.ERROR)
    _configured = True


def redact_log_extra(**extra: Any) -> dict[str, Any]:
    return {key: redact_log_value(value, key=key) for key, value in extra.items()}


def redact_log_value(value: Any, *, key: str | None = None, depth: int = 0) -> Any:
    if key and _is_sensitive_key(key):
        return REDACTED
    if depth >= 6:
        return "<redaction-depth-limit>"
    if isinstance(value, dict):
        return {
            item_key: redact_log_value(item_value, key=str(item_key), depth=depth + 1)
            for item_key, item_value in value.items()
        }
    if isinstance(value, list):
        return [redact_log_value(item, depth=depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_log_value(item, depth=depth + 1) for item in value)
    return value


def redact_query_string(query: str) -> str:
    if not query:
        return ""
    pairs = parse_qsl(query, keep_blank_values=True)
    redacted = [(key, REDACTED if _is_sensitive_query_key(key) else value) for key, value in pairs]
    return urlencode(redacted, doseq=True, safe="*")


def _is_sensitive_query_key(key: str) -> bool:
    normalized = _normalize_key(key)
    return normalized in SENSITIVE_QUERY_KEYS or _is_sensitive_key(normalized)


def _is_sensitive_key(key: str) -> bool:
    normalized = _normalize_key(key)
    if normalized in SENSITIVE_EXACT_KEYS:
        return True
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def _normalize_key(key: str) -> str:
    return key.strip().lower().replace("-", "_")
