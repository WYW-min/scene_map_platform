from __future__ import annotations

import asyncio
import os
import socket
from collections.abc import Awaitable, Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import and_, delete, exists, func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.db import SessionLocal, engine
from app.domains.enums import ImportJobStatus
from app.models.imports import ImportJob, ImportJobItem
from app.models.time import utc_now


LOCK_NAME = "scene_map_import_job_item_cleanup"
TERMINAL_IMPORT_JOB_STATUSES = {
    ImportJobStatus.SUCCEEDED.value,
    ImportJobStatus.FAILED.value,
    ImportJobStatus.CANCELLED.value,
    ImportJobStatus.EXPIRED.value,
    ImportJobStatus.VALIDATION_REJECTED.value,
    ImportJobStatus.VALIDATION_ERROR.value,
}


@dataclass(frozen=True)
class ImportJobItemCleanupConfig:
    enabled: bool
    interval_seconds: int
    retain_days: int
    batch_job_limit: int
    item_count_threshold: int
    lock_name: str = LOCK_NAME


@dataclass(frozen=True)
class ImportJobItemCleanupResult:
    cleanup_run_id: str
    owner_instance: str
    status: str
    skipped_reason: str
    lock_enabled: bool
    lock_acquired: bool
    lock_strategy: str
    retain_days: int
    batch_job_limit: int
    item_count_threshold: int
    item_total_count: int
    threshold_exceeded: bool
    candidate_job_count: int
    cleaned_job_count: int
    deleted_item_count: int
    cleaned_job_codes: tuple[str, ...] = ()

    def to_log_extra(self) -> dict:
        return {
            "component": "import_job_item_cleanup",
            "cleanup_run_id": self.cleanup_run_id,
            "owner_instance": self.owner_instance,
            "status": self.status,
            "skipped_reason": self.skipped_reason,
            "lock_enabled": self.lock_enabled,
            "lock_acquired": self.lock_acquired,
            "lock_strategy": self.lock_strategy,
            "retain_days": self.retain_days,
            "batch_job_limit": self.batch_job_limit,
            "item_count_threshold": self.item_count_threshold,
            "item_total_count": self.item_total_count,
            "threshold_exceeded": self.threshold_exceeded,
            "candidate_job_count": self.candidate_job_count,
            "cleaned_job_count": self.cleaned_job_count,
            "deleted_item_count": self.deleted_item_count,
            "cleaned_job_codes": list(self.cleaned_job_codes),
        }


SessionScopeFactory = Callable[[], AbstractContextManager[Session]]
SleepFunc = Callable[[int], Awaitable[None]]
ToThreadFunc = Callable[
    [Callable[[], ImportJobItemCleanupResult]],
    Awaitable[ImportJobItemCleanupResult],
]


def cleanup_config_from_settings() -> ImportJobItemCleanupConfig:
    return ImportJobItemCleanupConfig(
        enabled=settings.import_job_item_cleanup_enabled,
        interval_seconds=settings.import_job_item_cleanup_interval_seconds,
        retain_days=settings.import_job_item_cleanup_retain_days,
        batch_job_limit=settings.import_job_item_cleanup_batch_job_limit,
        item_count_threshold=settings.import_job_item_cleanup_item_count_threshold,
    )


async def start_import_job_item_cleanup_task() -> asyncio.Task | None:
    config = cleanup_config_from_settings()
    if not config.enabled:
        logger.bind(component="import_job_item_cleanup").info(
            "import job item cleanup disabled"
        )
        return None
    task = asyncio.create_task(
        run_import_job_item_cleanup_loop(),
        name="import-job-item-cleanup",
    )
    logger.bind(
        component="import_job_item_cleanup",
        interval_seconds=config.interval_seconds,
        retain_days=config.retain_days,
        batch_job_limit=config.batch_job_limit,
        item_count_threshold=config.item_count_threshold,
    ).info("import job item cleanup scheduled")
    return task


async def stop_import_job_item_cleanup_task(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    logger.bind(component="import_job_item_cleanup").info("import job item cleanup stopped")


async def run_import_job_item_cleanup_loop(
    *,
    cleanup_func: Callable[[], ImportJobItemCleanupResult] | None = None,
    sleep_func: SleepFunc = asyncio.sleep,
    to_thread_func: ToThreadFunc = asyncio.to_thread,
) -> None:
    while True:
        interval_seconds = cleanup_config_from_settings().interval_seconds
        await sleep_func(interval_seconds)
        try:
            await to_thread_func(cleanup_func or cleanup_import_job_items_once)
        except Exception as exc:
            logger.bind(
                component="import_job_item_cleanup",
                exception_type=type(exc).__name__,
            ).exception("import job item cleanup loop iteration failed; will retry")


def cleanup_import_job_items_once(
    config: ImportJobItemCleanupConfig | None = None,
    *,
    session_scope_factory: SessionScopeFactory | None = None,
    lock_enabled: bool = True,
    now_func: Callable[[], datetime] = utc_now,
) -> ImportJobItemCleanupResult:
    cleanup_config = config or cleanup_config_from_settings()
    cleanup_run_id = _new_cleanup_run_id()
    owner_instance = _owner_instance()
    session_scope = session_scope_factory or _cleanup_session_scope
    if not cleanup_config.enabled:
        result = _build_result(
            cleanup_config,
            cleanup_run_id=cleanup_run_id,
            owner_instance=owner_instance,
            status="skipped",
            skipped_reason="disabled",
            lock_enabled=lock_enabled,
        )
        _log_cleanup_result(result)
        return result

    lock_acquired = False
    lock_strategy = "disabled"
    with session_scope() as db:
        try:
            if lock_enabled:
                lock_strategy = _lock_strategy(db)
                lock_acquired = _acquire_cleanup_lock(db, cleanup_config.lock_name)
                if not lock_acquired:
                    result = _build_result(
                        cleanup_config,
                        cleanup_run_id=cleanup_run_id,
                        owner_instance=owner_instance,
                        status="skipped",
                        skipped_reason="lock_not_acquired",
                        lock_enabled=lock_enabled,
                        lock_acquired=False,
                        lock_strategy=lock_strategy,
                    )
                    _log_cleanup_result(result)
                    return result

            item_total_count = _count_items(db)
            threshold_exceeded = (
                cleanup_config.item_count_threshold > 0
                and item_total_count > cleanup_config.item_count_threshold
            )
            cutoff = now_func() - timedelta(days=cleanup_config.retain_days)
            candidate_job_count = _count_candidate_jobs(
                db,
                cutoff=cutoff,
                threshold_exceeded=threshold_exceeded,
            )
            candidates = _list_candidate_jobs(
                db,
                cutoff=cutoff,
                threshold_exceeded=threshold_exceeded,
                limit=cleanup_config.batch_job_limit,
            )
            if not candidates:
                result = _build_result(
                    cleanup_config,
                    cleanup_run_id=cleanup_run_id,
                    owner_instance=owner_instance,
                    status="noop",
                    skipped_reason="no_candidate_jobs",
                    lock_enabled=lock_enabled,
                    lock_acquired=lock_acquired,
                    lock_strategy=lock_strategy,
                    item_total_count=item_total_count,
                    threshold_exceeded=threshold_exceeded,
                    candidate_job_count=candidate_job_count,
                )
                _log_cleanup_result(result)
                return result

            job_ids = [job_id for job_id, _job_code in candidates]
            deleted_item_count = _delete_items_for_jobs(db, job_ids)
            db.commit()
            result = _build_result(
                cleanup_config,
                cleanup_run_id=cleanup_run_id,
                owner_instance=owner_instance,
                status="success",
                skipped_reason="",
                lock_enabled=lock_enabled,
                lock_acquired=lock_acquired,
                lock_strategy=lock_strategy,
                item_total_count=item_total_count,
                threshold_exceeded=threshold_exceeded,
                candidate_job_count=candidate_job_count,
                cleaned_job_count=len(job_ids),
                deleted_item_count=deleted_item_count,
                cleaned_job_codes=tuple(job_code for _job_id, job_code in candidates),
            )
            _log_cleanup_result(result)
            return result
        except Exception:
            db.rollback()
            logger.bind(
                component="import_job_item_cleanup",
                cleanup_run_id=cleanup_run_id,
                owner_instance=owner_instance,
            ).exception("import job item cleanup failed")
            raise
        finally:
            if lock_acquired:
                _release_cleanup_lock(db, cleanup_config.lock_name, cleanup_run_id)


@contextmanager
def _cleanup_session_scope() -> Iterator[Session]:
    with engine.connect() as connection:
        db = SessionLocal(bind=connection)
        try:
            yield db
        finally:
            db.close()


def _new_cleanup_run_id() -> str:
    return f"cleanup-{uuid4().hex}"


def _owner_instance() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


def _lock_strategy(db: Session) -> str:
    bind = db.get_bind()
    if bind.dialect.name == "mysql":
        return "mysql_get_lock"
    return "local_noop"


def _acquire_cleanup_lock(db: Session, lock_name: str) -> bool:
    if _lock_strategy(db) != "mysql_get_lock":
        return True
    value = db.execute(
        text("SELECT GET_LOCK(:lock_name, 0)"),
        {"lock_name": lock_name},
    ).scalar()
    return value == 1


def _release_cleanup_lock(db: Session, lock_name: str, cleanup_run_id: str) -> None:
    if _lock_strategy(db) != "mysql_get_lock":
        return
    try:
        db.execute(
            text("SELECT RELEASE_LOCK(:lock_name)"),
            {"lock_name": lock_name},
        ).scalar()
    except SQLAlchemyError:
        logger.bind(
            component="import_job_item_cleanup",
            cleanup_run_id=cleanup_run_id,
        ).exception("import job item cleanup lock release failed")


def _count_items(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(ImportJobItem)) or 0)


def _count_candidate_jobs(
    db: Session,
    *,
    cutoff: datetime,
    threshold_exceeded: bool,
) -> int:
    statement = select(func.count()).select_from(ImportJob).where(
        *_candidate_conditions(cutoff=cutoff, threshold_exceeded=threshold_exceeded)
    )
    return int(db.scalar(statement) or 0)


def _list_candidate_jobs(
    db: Session,
    *,
    cutoff: datetime,
    threshold_exceeded: bool,
    limit: int,
) -> list[tuple[int, str]]:
    statement = (
        select(ImportJob.id, ImportJob.job_code)
        .where(*_candidate_conditions(cutoff=cutoff, threshold_exceeded=threshold_exceeded))
        .order_by(ImportJob.completed_at.asc(), ImportJob.updated_at.asc(), ImportJob.id.asc())
        .limit(limit)
    )
    return [(int(job_id), str(job_code)) for job_id, job_code in db.execute(statement).all()]


def _candidate_conditions(
    *,
    cutoff: datetime,
    threshold_exceeded: bool,
) -> tuple:
    item_exists = exists().where(ImportJobItem.job_id == ImportJob.id)
    conditions = [
        ImportJob.status.in_(TERMINAL_IMPORT_JOB_STATUSES),
        item_exists,
    ]
    if not threshold_exceeded:
        conditions.append(
            or_(
                ImportJob.completed_at <= cutoff,
                and_(ImportJob.completed_at.is_(None), ImportJob.updated_at <= cutoff),
            )
        )
    return tuple(conditions)


def _delete_items_for_jobs(db: Session, job_ids: list[int]) -> int:
    result = db.execute(delete(ImportJobItem).where(ImportJobItem.job_id.in_(job_ids)))
    return int(result.rowcount or 0)


def _build_result(
    config: ImportJobItemCleanupConfig,
    *,
    cleanup_run_id: str,
    owner_instance: str,
    status: str,
    skipped_reason: str,
    lock_enabled: bool,
    lock_acquired: bool = False,
    lock_strategy: str = "disabled",
    item_total_count: int = 0,
    threshold_exceeded: bool = False,
    candidate_job_count: int = 0,
    cleaned_job_count: int = 0,
    deleted_item_count: int = 0,
    cleaned_job_codes: tuple[str, ...] = (),
) -> ImportJobItemCleanupResult:
    return ImportJobItemCleanupResult(
        cleanup_run_id=cleanup_run_id,
        owner_instance=owner_instance,
        status=status,
        skipped_reason=skipped_reason,
        lock_enabled=lock_enabled,
        lock_acquired=lock_acquired,
        lock_strategy=lock_strategy,
        retain_days=config.retain_days,
        batch_job_limit=config.batch_job_limit,
        item_count_threshold=config.item_count_threshold,
        item_total_count=item_total_count,
        threshold_exceeded=threshold_exceeded,
        candidate_job_count=candidate_job_count,
        cleaned_job_count=cleaned_job_count,
        deleted_item_count=deleted_item_count,
        cleaned_job_codes=cleaned_job_codes,
    )


def _log_cleanup_result(result: ImportJobItemCleanupResult) -> None:
    event = logger.bind(**result.to_log_extra())
    if result.status == "success":
        event.success("import job item cleanup completed")
        return
    if result.status == "skipped":
        event.info("import job item cleanup skipped")
        return
    event.info("import job item cleanup completed with no candidates")


__all__ = [
    "ImportJobItemCleanupConfig",
    "ImportJobItemCleanupResult",
    "cleanup_config_from_settings",
    "cleanup_import_job_items_once",
    "run_import_job_item_cleanup_loop",
    "start_import_job_item_cleanup_task",
    "stop_import_job_item_cleanup_task",
]
