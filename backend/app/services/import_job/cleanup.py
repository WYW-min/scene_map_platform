from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, delete, exists, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.domains.enums import ImportJobStatus
from app.models.imports import ImportJob, ImportJobItem
from app.models.time import utc_now
from app.services.cleanup import (
    PeriodicCleanupTaskConfig,
    acquire_cleanup_lock,
    cleanup_lock_strategy,
    cleanup_session_scope,
    new_cleanup_run_id,
    owner_instance,
    parse_duration_seconds,
    release_cleanup_lock,
    run_periodic_cleanup_loop,
    start_periodic_cleanup_task,
    stop_periodic_cleanup_task,
)


LOCK_NAME = "scene_map_import_job_item_cleanup"
TERMINAL_IMPORT_JOB_STATUSES = {
    ImportJobStatus.SUCCEEDED.value,
    ImportJobStatus.FAILED.value,
    ImportJobStatus.CANCELLED.value,
    ImportJobStatus.EXPIRED.value,
    ImportJobStatus.VALIDATION_REJECTED.value,
    ImportJobStatus.VALIDATION_ERROR.value,
}
STATUS_LABELS = {
    "success": "成功",
    "skipped": "跳过",
    "noop": "无候选",
}
SKIPPED_REASON_LABELS = {
    "": "",
    "disabled": "配置未启用",
    "lock_not_acquired": "未获得清理锁",
    "no_candidate_jobs": "没有符合条件的导入任务",
}


@dataclass(frozen=True)
class ImportJobItemCleanupConfig:
    enabled: bool
    scan_interval: str
    scan_interval_seconds: int
    finished_item_retention: str
    finished_item_retention_seconds: int
    job_batch_limit: int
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
    scan_interval: str
    finished_item_retention: str
    job_batch_limit: int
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
            "status_label": STATUS_LABELS.get(self.status, self.status),
            "skipped_reason": self.skipped_reason,
            "skipped_reason_label": SKIPPED_REASON_LABELS.get(
                self.skipped_reason, self.skipped_reason
            ),
            "lock_enabled": self.lock_enabled,
            "lock_acquired": self.lock_acquired,
            "lock_strategy": self.lock_strategy,
            "scan_interval": self.scan_interval,
            "finished_item_retention": self.finished_item_retention,
            "job_batch_limit": self.job_batch_limit,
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
        scan_interval=settings.import_job_item_cleanup_scan_interval,
        scan_interval_seconds=parse_duration_seconds(
            settings.import_job_item_cleanup_scan_interval,
            field_name="import_job_item_cleanup.scan_interval",
        ),
        finished_item_retention=settings.import_job_item_cleanup_finished_item_retention,
        finished_item_retention_seconds=parse_duration_seconds(
            settings.import_job_item_cleanup_finished_item_retention,
            field_name="import_job_item_cleanup.finished_item_retention",
        ),
        job_batch_limit=settings.import_job_item_cleanup_job_batch_limit,
    )


async def start_import_job_item_cleanup_task() -> asyncio.Task | None:
    config = cleanup_config_from_settings()
    return await start_periodic_cleanup_task(
        config=PeriodicCleanupTaskConfig(
            enabled=config.enabled,
            interval_seconds=config.scan_interval_seconds,
            component="import_job_item_cleanup",
            task_name="import-job-item-cleanup",
            disabled_message="导入任务明细清理未启用",
            scheduled_message="导入任务明细清理已调度",
            stopped_message="导入任务明细清理已停止",
            scheduled_log_extra={
                "scan_interval": config.scan_interval,
                "finished_item_retention": config.finished_item_retention,
                "job_batch_limit": config.job_batch_limit,
            },
        ),
        loop_factory=run_import_job_item_cleanup_loop,
    )


async def stop_import_job_item_cleanup_task(task: asyncio.Task | None) -> None:
    await stop_periodic_cleanup_task(
        task,
        component="import_job_item_cleanup",
        stopped_message="导入任务明细清理已停止",
    )


async def run_import_job_item_cleanup_loop(
    *,
    cleanup_func: Callable[[], ImportJobItemCleanupResult] | None = None,
    sleep_func: SleepFunc = asyncio.sleep,
    to_thread_func: ToThreadFunc = asyncio.to_thread,
) -> None:
    await run_periodic_cleanup_loop(
        interval_seconds_provider=lambda: cleanup_config_from_settings().scan_interval_seconds,
        cleanup_func=cleanup_func or cleanup_import_job_items_once,
        component="import_job_item_cleanup",
        failure_message="导入任务明细清理本轮执行异常，将在下一轮重试",
        sleep_func=sleep_func,
        to_thread_func=to_thread_func,
    )


def cleanup_import_job_items_once(
    config: ImportJobItemCleanupConfig | None = None,
    *,
    session_scope_factory: SessionScopeFactory | None = None,
    lock_enabled: bool = True,
    now_func: Callable[[], datetime] = utc_now,
) -> ImportJobItemCleanupResult:
    cleanup_config = config or cleanup_config_from_settings()
    cleanup_run_id = new_cleanup_run_id()
    cleanup_owner_instance = owner_instance()
    session_scope = session_scope_factory or cleanup_session_scope
    if not cleanup_config.enabled:
        result = _build_result(
            cleanup_config,
            cleanup_run_id=cleanup_run_id,
            owner_instance=cleanup_owner_instance,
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
                        owner_instance=cleanup_owner_instance,
                        status="skipped",
                        skipped_reason="lock_not_acquired",
                        lock_enabled=lock_enabled,
                        lock_acquired=False,
                        lock_strategy=lock_strategy,
                    )
                    _log_cleanup_result(result)
                    return result

            cutoff = now_func() - timedelta(seconds=cleanup_config.finished_item_retention_seconds)
            candidate_job_count = _count_candidate_jobs(
                db,
                cutoff=cutoff,
            )
            candidates = _list_candidate_jobs(
                db,
                cutoff=cutoff,
                limit=cleanup_config.job_batch_limit,
            )
            if not candidates:
                result = _build_result(
                    cleanup_config,
                    cleanup_run_id=cleanup_run_id,
                    owner_instance=cleanup_owner_instance,
                    status="noop",
                    skipped_reason="no_candidate_jobs",
                    lock_enabled=lock_enabled,
                    lock_acquired=lock_acquired,
                    lock_strategy=lock_strategy,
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
                owner_instance=cleanup_owner_instance,
                status="success",
                skipped_reason="",
                lock_enabled=lock_enabled,
                lock_acquired=lock_acquired,
                lock_strategy=lock_strategy,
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
                owner_instance=cleanup_owner_instance,
            ).exception("导入任务明细清理失败")
            raise
        finally:
            if lock_acquired:
                _release_cleanup_lock(db, cleanup_config.lock_name, cleanup_run_id)


def _lock_strategy(db: Session) -> str:
    return cleanup_lock_strategy(db)


def _acquire_cleanup_lock(db: Session, lock_name: str) -> bool:
    return acquire_cleanup_lock(db, lock_name)


def _release_cleanup_lock(db: Session, lock_name: str, cleanup_run_id: str) -> None:
    release_cleanup_lock(
        db,
        lock_name,
        cleanup_run_id=cleanup_run_id,
        component="import_job_item_cleanup",
    )


def _count_candidate_jobs(
    db: Session,
    *,
    cutoff: datetime,
) -> int:
    statement = (
        select(func.count()).select_from(ImportJob).where(*_candidate_conditions(cutoff=cutoff))
    )
    return int(db.scalar(statement) or 0)


def _list_candidate_jobs(
    db: Session,
    *,
    cutoff: datetime,
    limit: int,
) -> list[tuple[int, str]]:
    statement = (
        select(ImportJob.id, ImportJob.job_code)
        .where(*_candidate_conditions(cutoff=cutoff))
        .order_by(ImportJob.completed_at.asc(), ImportJob.updated_at.asc(), ImportJob.id.asc())
        .limit(limit)
    )
    return [(int(job_id), str(job_code)) for job_id, job_code in db.execute(statement).all()]


def _candidate_conditions(
    *,
    cutoff: datetime,
) -> tuple:
    item_exists = exists().where(ImportJobItem.job_id == ImportJob.id)
    return (
        ImportJob.status.in_(TERMINAL_IMPORT_JOB_STATUSES),
        item_exists,
        or_(
            ImportJob.completed_at <= cutoff,
            and_(ImportJob.completed_at.is_(None), ImportJob.updated_at <= cutoff),
        ),
    )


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
        scan_interval=config.scan_interval,
        finished_item_retention=config.finished_item_retention,
        job_batch_limit=config.job_batch_limit,
        candidate_job_count=candidate_job_count,
        cleaned_job_count=cleaned_job_count,
        deleted_item_count=deleted_item_count,
        cleaned_job_codes=cleaned_job_codes,
    )


def _log_cleanup_result(result: ImportJobItemCleanupResult) -> None:
    event = logger.bind(**result.to_log_extra())
    if result.status == "success":
        event.success(
            f"导入任务明细清理完成：清理 {result.cleaned_job_count} 个任务，"
            f"删除 {result.deleted_item_count} 条明细"
        )
        return
    if result.status == "skipped":
        event.info(
            f"导入任务明细清理已跳过："
            f"{SKIPPED_REASON_LABELS.get(result.skipped_reason, result.skipped_reason)}"
        )
        return
    event.debug("导入任务明细清理完成：没有符合条件的终态任务")


__all__ = [
    "ImportJobItemCleanupConfig",
    "ImportJobItemCleanupResult",
    "cleanup_config_from_settings",
    "cleanup_import_job_items_once",
    "run_import_job_item_cleanup_loop",
    "start_import_job_item_cleanup_task",
    "stop_import_job_item_cleanup_task",
]
