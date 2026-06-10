from __future__ import annotations

import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db import SessionLocal, engine


@contextmanager
def cleanup_session_scope() -> Iterator[Session]:
    with engine.connect() as connection:
        db = SessionLocal(bind=connection)
        try:
            yield db
        finally:
            db.close()


def new_cleanup_run_id() -> str:
    return f"cleanup-{uuid4().hex}"


def owner_instance() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


__all__ = ["cleanup_session_scope", "new_cleanup_run_id", "owner_instance"]
