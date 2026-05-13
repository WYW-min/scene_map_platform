from __future__ import annotations

import logging
import sys
from pathlib import Path

from loguru import logger as _logger

from app.core.config import settings


logger = _logger
_configured = False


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

    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.scene_map_log_level.upper(),
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
            "{name}:{function}:{line} | {message} | {extra}"
        ),
        backtrace=settings.scene_map_mode == "dev",
        diagnose=settings.scene_map_mode == "dev",
        enqueue=False,
    )
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        logging.getLogger(logger_name).handlers = [InterceptHandler()]
        logging.getLogger(logger_name).propagate = False
    _configured = True
