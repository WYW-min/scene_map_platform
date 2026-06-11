from __future__ import annotations

from collections.abc import Callable
from time import monotonic

from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.db import SessionLocal
from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob
from app.repositories.import_jobs import ImportJobRepository
from app.services.import_job.details import import_type_label
from app.schemas.scene_categories import SceneCategoryImportRow
from app.schemas.standard_rules import StandardRuleImportRow
from app.services.import_job.preparation import prepare_file, prepare_rows
from app.services.import_job.progress import validation_progress_notifier, write_progress_notifier
from app.services.import_job.runtime import discard_running_job, is_worker_running, spawn_once
from app.services.import_job.transitions import (
    mark_job_cancelled,
    mark_job_failed_retryable,
    mark_job_paused,
    mark_job_succeeded,
    mark_job_validated,
    mark_validation_error,
    mark_validation_finished,
)
from app.services.import_job.types import (
    ImportJobCancelled,
    ImportJobPaused,
    ImportJobResetRequested,
    ImportJobValidationCancelled,
)
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.project import ProjectActor
from app.services.scene_category import SceneCategoryService
from app.services.scene_category.import_columns import (
    IMPORT_HEADER_BY_FIELD as SCENE_IMPORT_HEADER_BY_FIELD,
)
from app.services.standard_rule import StandardRuleService
from app.services.standard_rule.import_columns import (
    IMPORT_HEADER_BY_FIELD as RULE_IMPORT_HEADER_BY_FIELD,
)


WRITE_CONTROL_CHECK_INTERVAL_SECONDS = 0.5


def spawn_validation_worker(
    job_code: str,
    *,
    import_type: str,
    project_id: int,
    actor: ProjectActor,
    content: bytes | None = None,
    filename: str = "",
    rows: list[dict] | None = None,
) -> None:
    spawn_once(
        job_code,
        target=run_import_validation_worker,
        args=(job_code, import_type, project_id, actor, content, filename, rows),
        name=f"import-validate-{job_code[:16]}",
    )


def spawn_worker(
    job_code: str,
    *,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
) -> None:
    spawn_once(
        job_code,
        target=run_import_job_worker,
        args=(job_code, actor, request_context),
        name=f"import-job-{job_code[:16]}",
    )


def run_import_validation_worker(
    job_code: str,
    import_type: str,
    project_id: int,
    actor: ProjectActor,
    content: bytes | None,
    filename: str,
    rows: list[dict] | None,
) -> None:
    started_at = monotonic()
    base_log = _import_log(
        action="validate_import",
        job_code=job_code,
        import_type=import_type,
        project_id=project_id,
        actor=actor,
        input_mode="rows" if rows is not None else "file",
        filename=filename,
        supplied_row_count=len(rows) if rows is not None else None,
    )
    base_log.info("导入校验任务开始")
    try:
        with SessionLocal() as db:
            try:
                raise_if_validation_cancel_requested(job_code)
                progress_callback = validation_progress_notifier(job_code)
                if rows is not None:
                    prepared = prepare_rows(
                        db,
                        import_type,
                        project_id=project_id,
                        rows=rows,
                        validation_progress_callback=progress_callback,
                    )
                else:
                    prepared = prepare_file(
                        db,
                        import_type,
                        project_id=project_id,
                        content=content or b"",
                        filename=filename,
                        validation_progress_callback=progress_callback,
                    )
                raise_if_validation_cancel_requested(job_code)
                mark_validation_finished(job_code, actor=actor, prepared=prepared)
                summary = prepared.result.get("summary", {})
                valid = bool(prepared.result.get("valid"))
                completion_log = base_log.bind(
                    result="success" if valid else "validation_rejected",
                    duration_ms=_duration_ms(started_at),
                    total_rows=summary.get("total", 0),
                    valid_rows=summary.get("valid", 0),
                    error_count=len(prepared.result.get("errors", [])),
                    warning_count=len(prepared.result.get("warnings", [])),
                )
                if valid:
                    completion_log.success("导入校验任务完成")
                else:
                    completion_log.warning("导入校验未通过")
            except ImportJobValidationCancelled:
                db.rollback()
                mark_job_cancelled(job_code, message="导入校验已取消")
                base_log.bind(
                    result="cancelled",
                    duration_ms=_duration_ms(started_at),
                ).info("导入校验任务已取消")
            except SceneMapError as exc:
                db.rollback()
                mark_validation_error(job_code, exc.message)
                base_log.bind(
                    result="failed",
                    duration_ms=_duration_ms(started_at),
                    error_code=exc.code,
                    error_message=exc.message,
                ).warning("导入校验任务业务失败")
            except Exception as exc:
                db.rollback()
                base_log.bind(
                    result="exception",
                    duration_ms=_duration_ms(started_at),
                    exception_type=type(exc).__name__,
                ).exception("导入校验任务系统异常")
                mark_validation_error(job_code, "导入校验异常，请稍后重试")
    finally:
        discard_running_job(job_code)


def run_import_job_worker(
    job_code: str,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
) -> None:
    started_at = monotonic()
    try:
        with SessionLocal() as db:
            repo = ImportJobRepository(db)
            job = repo.get_by_code(job_code)
            if job is None:
                logger.bind(
                    component="import_job",
                    action="write_import",
                    result="skipped",
                    job_code=job_code,
                    skipped_reason="job_not_found",
                ).warning("导入写入任务跳过：任务不存在")
                return
            rows = load_job_rows(repo, job)
            base_log = _import_log(
                action="write_import",
                job_code=job_code,
                import_type=job.import_type,
                project_id=job.project_id,
                actor=actor,
                request_context=request_context,
                total_rows=len(rows),
                source_filename=job.source_filename,
            )
            base_log.info("导入写入任务开始")
            try:
                control_checker = WriteControlChecker(job_code, total_rows=len(rows))
                result = commit_job_rows(
                    db,
                    job,
                    rows,
                    actor=actor,
                    request_context=request_context,
                    progress_callback=write_progress_notifier(job_code, len(rows)),
                    cancel_checker=control_checker.check,
                )
                control_checker.force_check()
                mark_job_succeeded(job_code, result)
                base_log.bind(
                    result="success",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=len(rows),
                    result_summary=result,
                ).success("导入写入任务完成")
            except ImportJobCancelled:
                db.rollback()
                mark_job_cancelled(job_code)
                base_log.bind(
                    result="cancelled",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=job.processed_rows,
                ).info("导入写入任务已取消")
            except ImportJobPaused:
                db.rollback()
                mark_job_paused(job_code, actor)
                base_log.bind(
                    result="paused",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=job.processed_rows,
                ).info("导入写入任务已中断")
            except ImportJobResetRequested:
                db.rollback()
                mark_job_validated(job_code, actor)
                base_log.bind(
                    result="reset",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=job.processed_rows,
                ).info("导入写入任务已回退到待写入")
            except SceneMapError as exc:
                db.rollback()
                mark_job_failed_retryable(job_code, exc)
                record_import_failure_audit(job_code, job, actor, request_context, exc)
                base_log.bind(
                    result="failed",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=job.processed_rows,
                    error_code=exc.code,
                    error_message=exc.message,
                ).warning("导入写入任务业务失败")
            except Exception as exc:
                db.rollback()
                base_log.bind(
                    result="exception",
                    duration_ms=_duration_ms(started_at),
                    processed_rows=job.processed_rows,
                    exception_type=type(exc).__name__,
                ).exception("导入写入任务系统异常")
                error = SceneMapError(
                    "INTERNAL_ERROR", "导入任务写入失败，请稍后重试", status_code=500
                )
                mark_job_failed_retryable(job_code, error)
                record_import_failure_audit(job_code, job, actor, request_context, error)
    finally:
        discard_running_job(job_code)


def load_job_rows(
    repo: ImportJobRepository,
    job: ImportJob,
) -> list[SceneCategoryImportRow] | list[StandardRuleImportRow]:
    items = repo.list_items(job.id)
    if job.import_type == ImportJobType.SCENE_CATEGORY.value:
        return [
            SceneCategoryImportRow.model_validate(
                {
                    **item.payload,
                    "source_row_number": item.source_row_number or None,
                    "source_field_labels": dict(SCENE_IMPORT_HEADER_BY_FIELD),
                }
            )
            for item in items
        ]
    return [
        StandardRuleImportRow.model_validate(
            {
                **item.payload,
                "source_row_number": item.source_row_number or None,
                "source_field_labels": dict(RULE_IMPORT_HEADER_BY_FIELD),
            }
        )
        for item in items
    ]


def commit_job_rows(
    db: Session,
    job: ImportJob,
    rows: list[SceneCategoryImportRow] | list[StandardRuleImportRow],
    *,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
    progress_callback: Callable[[int], None],
    cancel_checker: Callable[[], None],
) -> dict:
    if job.import_type == ImportJobType.SCENE_CATEGORY.value:
        return SceneCategoryService(db).commit_import_rows(
            rows,  # type: ignore[arg-type]
            actor=actor,
            import_job_code=job.job_code,
            request_context=request_context,
            progress_callback=progress_callback,
            cancel_checker=cancel_checker,
        )
    return StandardRuleService(db).commit_import_rows(
        rows,  # type: ignore[arg-type]
        actor=actor,
        import_job_code=job.job_code,
        request_context=request_context,
        progress_callback=progress_callback,
        cancel_checker=cancel_checker,
    )


def raise_if_cancel_requested(job_code: str) -> None:
    with SessionLocal() as db:
        job = ImportJobRepository(db).get_by_code(job_code)
        if job is None:
            return
        if job.status in {ImportJobStatus.CANCELLING.value, ImportJobStatus.CANCELLED.value}:
            raise ImportJobCancelled()
        if job.status == ImportJobStatus.RESETTING.value:
            raise ImportJobResetRequested()
        if job.status == ImportJobStatus.PAUSED.value:
            raise ImportJobPaused()


class WriteControlChecker:
    def __init__(
        self,
        job_code: str,
        *,
        total_rows: int,
        min_interval_seconds: float = WRITE_CONTROL_CHECK_INTERVAL_SECONDS,
        checker: Callable[[str], None] = raise_if_cancel_requested,
    ) -> None:
        self.job_code = job_code
        self.min_step = max(1, max(total_rows, 0) // 50)
        self.min_interval_seconds = max(min_interval_seconds, 0)
        self.checker = checker
        self._calls = 0
        self._last_checked_call = -1
        self._last_checked_at = 0.0

    def check(self) -> None:
        self._calls += 1
        now = monotonic()
        if (
            self._last_checked_call < 0
            or self._calls - self._last_checked_call >= self.min_step
            or now - self._last_checked_at >= self.min_interval_seconds
        ):
            self._run_check(now)

    def force_check(self) -> None:
        self._run_check(monotonic())

    def _run_check(self, checked_at: float) -> None:
        self.checker(self.job_code)
        self._last_checked_call = self._calls
        self._last_checked_at = checked_at


def raise_if_validation_cancel_requested(job_code: str) -> None:
    with SessionLocal() as db:
        job = ImportJobRepository(db).get_by_code(job_code)
        if job is None:
            return
        if job.status in {
            ImportJobStatus.CANCELLING.value,
            ImportJobStatus.CANCELLED.value,
        }:
            raise ImportJobValidationCancelled()


def record_import_failure_audit(
    job_code: str,
    job: ImportJob,
    actor: ProjectActor,
    request_context: AuditRequestContext | None,
    exc: SceneMapError,
) -> None:
    module_code = "information.scene"
    module_name = "信息配置-场景信息"
    operation_code = "scene.import"
    operation_name = "批量导入场景分类"
    if job.import_type == ImportJobType.STANDARD_RULE.value:
        module_code = "standard.rule"
        module_name = "标准规则库"
        operation_code = "rule.import"
        operation_name = "批量导入标准规则"
    with SessionLocal() as db:
        AuditLogService(db).record_operation(
            module_code=module_code,
            module_name=module_name,
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type="import",
            target_type="import_job",
            target_id=job_code,
            target_code=job_code,
            target_name=operation_name,
            project_id=job.project_id,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
            result="failure",
            error_code=exc.code,
            error_message=exc.message,
        )
        db.commit()


def _import_log(
    *,
    action: str,
    job_code: str,
    import_type: str,
    project_id: int,
    actor: ProjectActor,
    request_context: AuditRequestContext | None = None,
    **extra,
):
    return logger.bind(
        component="import_job",
        action=action,
        job_code=job_code,
        import_type=import_type,
        import_type_label=import_type_label(import_type),
        project_id=project_id,
        actor_id=actor.user_id,
        actor_name=actor.display_name,
        request_id=(request_context.request_id if request_context else ""),
        **extra,
    )


def _duration_ms(started_at: float) -> float:
    return round((monotonic() - started_at) * 1000, 2)


__all__ = [
    "is_worker_running",
    "spawn_validation_worker",
    "spawn_worker",
]
