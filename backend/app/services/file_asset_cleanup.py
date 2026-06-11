from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import distinct, exists, func, select
from sqlalchemy.orm import Session

from app.adapters.file_storage import FileStorageProvider, get_file_storage_provider
from app.core.config import settings
from app.core.logging import logger
from app.domains.enums import FileAssetStatus
from app.models.files import FileAsset
from app.models.projects import SceneCategoryImage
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

LOCK_NAME = "scene_map_file_asset_cleanup"
SCENE_CATEGORY_IMAGE_SCOPE = "scene_category_image"
STATUS_LABELS = {
    "success": "成功",
    "partial_success": "部分成功",
    "failed": "失败",
    "skipped": "跳过",
    "noop": "无候选",
}
SKIPPED_REASON_LABELS = {
    "": "",
    "disabled": "配置未启用",
    "lock_not_acquired": "未获得清理锁",
    "no_candidate_assets": "没有符合条件的文件资产",
}


@dataclass(frozen=True)
class FileAssetCleanupConfig:
    enabled: bool
    scan_interval: str
    scan_interval_seconds: int
    unreferenced_retention: str
    unreferenced_retention_seconds: int
    batch_limit: int
    lock_name: str = LOCK_NAME


@dataclass(frozen=True)
class FileAssetCleanupResult:
    cleanup_run_id: str
    owner_instance: str
    status: str
    skipped_reason: str
    lock_enabled: bool
    lock_acquired: bool
    lock_strategy: str
    scope: str
    scan_interval: str
    unreferenced_retention: str
    batch_limit: int
    active_asset_count: int
    referenced_asset_count: int
    unreferenced_asset_count: int
    candidate_asset_count: int
    cleaned_asset_count: int
    failed_asset_count: int
    cleaned_file_codes: tuple[str, ...] = ()
    failed_file_codes: tuple[str, ...] = ()
    unknown_scopes: tuple[str, ...] = ()

    def to_log_extra(self) -> dict:
        return {
            "component": "file_asset_cleanup",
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
            "scope": self.scope,
            "scan_interval": self.scan_interval,
            "unreferenced_retention": self.unreferenced_retention,
            "batch_limit": self.batch_limit,
            "active_asset_count": self.active_asset_count,
            "referenced_asset_count": self.referenced_asset_count,
            "unreferenced_asset_count": self.unreferenced_asset_count,
            "candidate_asset_count": self.candidate_asset_count,
            "cleaned_asset_count": self.cleaned_asset_count,
            "failed_asset_count": self.failed_asset_count,
            "cleaned_file_codes": list(self.cleaned_file_codes),
            "failed_file_codes": list(self.failed_file_codes),
            "unknown_scopes": list(self.unknown_scopes),
        }


SessionScopeFactory = Callable[[], AbstractContextManager[Session]]
StorageFactory = Callable[[], FileStorageProvider]
SleepFunc = Callable[[int], Awaitable[None]]
ToThreadFunc = Callable[
    [Callable[[], FileAssetCleanupResult]],
    Awaitable[FileAssetCleanupResult],
]


def cleanup_config_from_settings() -> FileAssetCleanupConfig:
    return FileAssetCleanupConfig(
        enabled=settings.file_asset_cleanup_enabled,
        scan_interval=settings.file_asset_cleanup_scan_interval,
        scan_interval_seconds=parse_duration_seconds(
            settings.file_asset_cleanup_scan_interval,
            field_name="file_asset_cleanup.scan_interval",
        ),
        unreferenced_retention=settings.file_asset_cleanup_unreferenced_retention,
        unreferenced_retention_seconds=parse_duration_seconds(
            settings.file_asset_cleanup_unreferenced_retention,
            field_name="file_asset_cleanup.unreferenced_retention",
        ),
        batch_limit=settings.file_asset_cleanup_batch_limit,
    )


async def start_file_asset_cleanup_task() -> asyncio.Task | None:
    config = cleanup_config_from_settings()
    return await start_periodic_cleanup_task(
        config=PeriodicCleanupTaskConfig(
            enabled=config.enabled,
            interval_seconds=config.scan_interval_seconds,
            component="file_asset_cleanup",
            task_name="file-asset-cleanup",
            disabled_message="文件资产清理未启用",
            scheduled_message="文件资产清理已调度",
            stopped_message="文件资产清理已停止",
            scheduled_log_extra={
                "scan_interval": config.scan_interval,
                "unreferenced_retention": config.unreferenced_retention,
                "batch_limit": config.batch_limit,
            },
        ),
        loop_factory=run_file_asset_cleanup_loop,
    )


async def stop_file_asset_cleanup_task(task: asyncio.Task | None) -> None:
    await stop_periodic_cleanup_task(
        task,
        component="file_asset_cleanup",
        stopped_message="文件资产清理已停止",
    )


async def run_file_asset_cleanup_loop(
    *,
    cleanup_func: Callable[[], FileAssetCleanupResult] | None = None,
    sleep_func: SleepFunc = asyncio.sleep,
    to_thread_func: ToThreadFunc = asyncio.to_thread,
) -> None:
    await run_periodic_cleanup_loop(
        interval_seconds_provider=lambda: cleanup_config_from_settings().scan_interval_seconds,
        cleanup_func=cleanup_func or cleanup_file_assets_once,
        component="file_asset_cleanup",
        failure_message="文件资产清理本轮执行异常，将在下一轮重试",
        sleep_func=sleep_func,
        to_thread_func=to_thread_func,
    )


def cleanup_file_assets_once(
    config: FileAssetCleanupConfig | None = None,
    *,
    session_scope_factory: SessionScopeFactory | None = None,
    storage_factory: StorageFactory = get_file_storage_provider,
    lock_enabled: bool = True,
    now_func: Callable[[], datetime] = utc_now,
) -> FileAssetCleanupResult:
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
                lock_strategy = cleanup_lock_strategy(db)
                lock_acquired = acquire_cleanup_lock(db, cleanup_config.lock_name)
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

            unknown_scopes = _list_unknown_active_scopes(db)
            active_count = _count_active_scene_image_assets(db)
            referenced_count = _count_referenced_scene_image_assets(db)
            unreferenced_count = max(active_count - referenced_count, 0)
            cutoff = now_func() - timedelta(seconds=cleanup_config.unreferenced_retention_seconds)
            candidate_count = _count_scene_image_candidates(db, cutoff=cutoff)
            candidates = _list_scene_image_candidates(
                db,
                cutoff=cutoff,
                limit=cleanup_config.batch_limit,
            )
            if not candidates:
                result = _build_result(
                    cleanup_config,
                    cleanup_run_id=cleanup_run_id,
                    owner_instance=cleanup_owner_instance,
                    status="noop",
                    skipped_reason="no_candidate_assets",
                    lock_enabled=lock_enabled,
                    lock_acquired=lock_acquired,
                    lock_strategy=lock_strategy,
                    active_asset_count=active_count,
                    referenced_asset_count=referenced_count,
                    unreferenced_asset_count=unreferenced_count,
                    candidate_asset_count=candidate_count,
                    unknown_scopes=unknown_scopes,
                )
                _log_cleanup_result(result)
                return result

            cleaned_file_codes: list[str] = []
            failed_file_codes: list[str] = []
            now = now_func()
            for asset in candidates:
                try:
                    storage = storage_factory()
                    _delete_asset_object(storage, asset)
                except Exception as exc:
                    failed_file_codes.append(asset.file_code)
                    logger.bind(
                        component="file_asset_cleanup",
                        cleanup_run_id=cleanup_run_id,
                        file_code=asset.file_code,
                        object_key=asset.object_key,
                        storage_provider=asset.storage_provider,
                        asset_scope=asset.asset_scope,
                        exception_type=type(exc).__name__,
                    ).exception("文件资产物理对象删除失败")
                    continue
                asset.status = FileAssetStatus.INACTIVE.value
                asset.is_deleted = True
                asset.updated_at = now
                cleaned_file_codes.append(asset.file_code)

            db.commit()
            status = _result_status(
                cleaned_count=len(cleaned_file_codes),
                failed_count=len(failed_file_codes),
            )
            result = _build_result(
                cleanup_config,
                cleanup_run_id=cleanup_run_id,
                owner_instance=cleanup_owner_instance,
                status=status,
                skipped_reason="",
                lock_enabled=lock_enabled,
                lock_acquired=lock_acquired,
                lock_strategy=lock_strategy,
                active_asset_count=active_count,
                referenced_asset_count=referenced_count,
                unreferenced_asset_count=unreferenced_count,
                candidate_asset_count=candidate_count,
                cleaned_asset_count=len(cleaned_file_codes),
                failed_asset_count=len(failed_file_codes),
                cleaned_file_codes=tuple(cleaned_file_codes),
                failed_file_codes=tuple(failed_file_codes),
                unknown_scopes=unknown_scopes,
            )
            _log_cleanup_result(result)
            return result
        except Exception:
            db.rollback()
            logger.bind(
                component="file_asset_cleanup",
                cleanup_run_id=cleanup_run_id,
                owner_instance=cleanup_owner_instance,
            ).exception("文件资产清理失败")
            raise
        finally:
            if lock_acquired:
                release_cleanup_lock(
                    db,
                    cleanup_config.lock_name,
                    cleanup_run_id=cleanup_run_id,
                    component="file_asset_cleanup",
                )


def _list_unknown_active_scopes(db: Session) -> tuple[str, ...]:
    rows = db.scalars(
        select(distinct(FileAsset.asset_scope)).where(
            FileAsset.status == FileAssetStatus.ACTIVE.value,
            FileAsset.is_deleted.is_(False),
            FileAsset.asset_scope != SCENE_CATEGORY_IMAGE_SCOPE,
        )
    ).all()
    return tuple(sorted(str(item) for item in rows if item))


def _count_active_scene_image_assets(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(FileAsset).where(*_active_scene_image_conditions())
        )
        or 0
    )


def _count_referenced_scene_image_assets(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(distinct(SceneCategoryImage.file_asset_id)))
            .select_from(SceneCategoryImage)
            .join(FileAsset, FileAsset.id == SceneCategoryImage.file_asset_id)
            .where(*_active_scene_image_conditions())
        )
        or 0
    )


def _count_scene_image_candidates(db: Session, *, cutoff: datetime) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(FileAsset)
            .where(*_scene_image_candidate_conditions(cutoff=cutoff))
        )
        or 0
    )


def _list_scene_image_candidates(
    db: Session,
    *,
    cutoff: datetime,
    limit: int,
) -> list[FileAsset]:
    return list(
        db.scalars(
            select(FileAsset)
            .where(*_scene_image_candidate_conditions(cutoff=cutoff))
            .order_by(FileAsset.updated_at.asc(), FileAsset.id.asc())
            .limit(limit)
        ).all()
    )


def _scene_image_candidate_conditions(*, cutoff: datetime) -> tuple:
    return (
        *_active_scene_image_conditions(),
        FileAsset.updated_at <= cutoff,
        _scene_image_unreferenced_condition(),
    )


def _active_scene_image_conditions() -> tuple:
    return (
        FileAsset.asset_scope == SCENE_CATEGORY_IMAGE_SCOPE,
        FileAsset.status == FileAssetStatus.ACTIVE.value,
        FileAsset.is_deleted.is_(False),
    )


def _scene_image_unreferenced_condition():
    return ~exists().where(SceneCategoryImage.file_asset_id == FileAsset.id)


def _delete_asset_object(storage: FileStorageProvider, asset: FileAsset) -> None:
    storage.delete_object(asset.object_key)


def _result_status(*, cleaned_count: int, failed_count: int) -> str:
    if failed_count == 0:
        return "success"
    if cleaned_count > 0:
        return "partial_success"
    return "failed"


def _build_result(
    config: FileAssetCleanupConfig,
    *,
    cleanup_run_id: str,
    owner_instance: str,
    status: str,
    skipped_reason: str,
    lock_enabled: bool,
    lock_acquired: bool = False,
    lock_strategy: str = "disabled",
    active_asset_count: int = 0,
    referenced_asset_count: int = 0,
    unreferenced_asset_count: int = 0,
    candidate_asset_count: int = 0,
    cleaned_asset_count: int = 0,
    failed_asset_count: int = 0,
    cleaned_file_codes: tuple[str, ...] = (),
    failed_file_codes: tuple[str, ...] = (),
    unknown_scopes: tuple[str, ...] = (),
) -> FileAssetCleanupResult:
    return FileAssetCleanupResult(
        cleanup_run_id=cleanup_run_id,
        owner_instance=owner_instance,
        status=status,
        skipped_reason=skipped_reason,
        lock_enabled=lock_enabled,
        lock_acquired=lock_acquired,
        lock_strategy=lock_strategy,
        scope=SCENE_CATEGORY_IMAGE_SCOPE,
        scan_interval=config.scan_interval,
        unreferenced_retention=config.unreferenced_retention,
        batch_limit=config.batch_limit,
        active_asset_count=active_asset_count,
        referenced_asset_count=referenced_asset_count,
        unreferenced_asset_count=unreferenced_asset_count,
        candidate_asset_count=candidate_asset_count,
        cleaned_asset_count=cleaned_asset_count,
        failed_asset_count=failed_asset_count,
        cleaned_file_codes=cleaned_file_codes,
        failed_file_codes=failed_file_codes,
        unknown_scopes=unknown_scopes,
    )


def _log_cleanup_result(result: FileAssetCleanupResult) -> None:
    event = logger.bind(**result.to_log_extra())
    if result.unknown_scopes:
        event.warning("文件资产清理发现未知业务范围，已跳过未知范围文件")
    if result.status == "success":
        event.success(
            f"文件资产清理完成：候选 {result.candidate_asset_count} 个，"
            f"删除 {result.cleaned_asset_count} 个，失败 {result.failed_asset_count} 个"
        )
        return
    if result.status == "partial_success":
        event.warning(
            f"文件资产清理部分成功：候选 {result.candidate_asset_count} 个，"
            f"删除 {result.cleaned_asset_count} 个，失败 {result.failed_asset_count} 个"
        )
        return
    if result.status == "failed":
        event.warning(f"文件资产清理失败：候选 {result.candidate_asset_count} 个均未删除")
        return
    if result.status == "skipped":
        event.info(
            f"文件资产清理已跳过："
            f"{SKIPPED_REASON_LABELS.get(result.skipped_reason, result.skipped_reason)}"
        )
        return
    event.debug(
        f"文件资产清理完成：没有符合条件的文件资产，"
        f"当前活跃 {result.active_asset_count} 个，已引用 {result.referenced_asset_count} 个"
    )


__all__ = [
    "FileAssetCleanupConfig",
    "FileAssetCleanupResult",
    "SCENE_CATEGORY_IMAGE_SCOPE",
    "cleanup_config_from_settings",
    "cleanup_file_assets_once",
    "run_file_asset_cleanup_loop",
    "start_file_asset_cleanup_task",
    "stop_file_asset_cleanup_task",
]
