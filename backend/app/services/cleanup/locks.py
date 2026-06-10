from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import logger


def cleanup_lock_strategy(db: Session) -> str:
    bind = db.get_bind()
    if bind.dialect.name == "mysql":
        return "mysql_get_lock"
    return "local_noop"


def acquire_cleanup_lock(db: Session, lock_name: str) -> bool:
    if cleanup_lock_strategy(db) != "mysql_get_lock":
        return True
    value = db.execute(
        text("SELECT GET_LOCK(:lock_name, 0)"),
        {"lock_name": lock_name},
    ).scalar()
    return value == 1


def release_cleanup_lock(
    db: Session,
    lock_name: str,
    *,
    cleanup_run_id: str,
    component: str,
) -> None:
    if cleanup_lock_strategy(db) != "mysql_get_lock":
        return
    try:
        db.execute(
            text("SELECT RELEASE_LOCK(:lock_name)"),
            {"lock_name": lock_name},
        ).scalar()
    except SQLAlchemyError:
        logger.bind(
            component=component,
            cleanup_run_id=cleanup_run_id,
        ).exception("cleanup lock release failed")


__all__ = ["acquire_cleanup_lock", "cleanup_lock_strategy", "release_cleanup_lock"]
