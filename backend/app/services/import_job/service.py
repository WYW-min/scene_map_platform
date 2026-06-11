from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.db import SessionLocal
from app.domains.enums import ImportJobStatus
from app.models.imports import ImportJob
from app.repositories.import_jobs import ImportJobRepository
from app.schemas.import_jobs import ImportJobDetail, ImportJobValidateResult
from app.services.import_job.details import import_status_label, import_type_label, job_detail
from app.services.import_job.preparation import (
    build_template,
    create_job_if_valid,
    create_validation_job,
    prepare_file,
    prepare_rows,
    required_button_code,
    validate_import_type,
)
from app.services.import_job.runtime import is_worker_running
from app.services.import_job.types import PreparedImportRows
from app.services.import_job.workers import spawn_validation_worker, spawn_worker
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


def clear_import_jobs() -> None:
    with SessionLocal() as db:
        ImportJobRepository(db).delete_mock_jobs()
        db.commit()


class ImportJobService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ImportJobRepository(db)

    @staticmethod
    def validate_import_type(import_type: str) -> str:
        return validate_import_type(import_type)

    @staticmethod
    def required_button_code(import_type: str) -> str:
        return required_button_code(import_type)

    def build_template(self, import_type: str) -> bytes:
        return build_template(import_type)

    def validate_file(
        self,
        import_type: str,
        *,
        project_id: int,
        content: bytes,
        filename: str,
        actor: ProjectActor,
    ) -> ImportJobValidateResult:
        prepared = prepare_file(
            self.db, import_type, project_id=project_id, content=content, filename=filename
        )
        return self._create_job_if_valid(
            import_type,
            project_id=project_id,
            source_filename=filename,
            actor=actor,
            prepared=prepared,
        )

    def validate_rows(
        self,
        import_type: str,
        *,
        project_id: int,
        rows: list[dict],
        actor: ProjectActor,
    ) -> ImportJobValidateResult:
        prepared = prepare_rows(self.db, import_type, project_id=project_id, rows=rows)
        return self._create_job_if_valid(
            import_type,
            project_id=project_id,
            source_filename="",
            actor=actor,
            prepared=prepared,
        )

    def start_validation_file(
        self,
        import_type: str,
        *,
        project_id: int,
        content: bytes,
        filename: str,
        actor: ProjectActor,
    ) -> ImportJobDetail:
        job = create_validation_job(
            self.repo,
            import_type,
            project_id=project_id,
            source_filename=filename,
            actor=actor,
        )
        self.db.commit()
        self._spawn_validation_worker(
            job.job_code,
            import_type=import_type,
            project_id=project_id,
            content=content,
            filename=filename,
            actor=actor,
        )
        return self.detail(job.job_code)

    def start_validation_rows(
        self,
        import_type: str,
        *,
        project_id: int,
        rows: list[dict],
        actor: ProjectActor,
    ) -> ImportJobDetail:
        job = create_validation_job(
            self.repo,
            import_type,
            project_id=project_id,
            source_filename="",
            actor=actor,
        )
        self.db.commit()
        self._spawn_validation_worker(
            job.job_code,
            import_type=import_type,
            project_id=project_id,
            rows=rows,
            actor=actor,
        )
        return self.detail(job.job_code)

    def detail(self, job_code: str) -> ImportJobDetail:
        return self._to_detail(self._require_job(job_code))

    def start(
        self, job_code: str, *, actor: ProjectActor, request_context: AuditRequestContext | None
    ) -> ImportJobDetail:
        job = self._require_job(job_code)
        self._ensure_job_startable(job)
        self.repo.mark_started(job, actor_id=actor.user_id, actor_name=actor.display_name)
        self.db.commit()
        self._spawn_worker(job.job_code, actor=actor, request_context=request_context)
        return self.detail(job_code)

    def resume(
        self, job_code: str, *, actor: ProjectActor, request_context: AuditRequestContext | None
    ) -> ImportJobDetail:
        job = self._require_job(job_code)
        if job.status not in {ImportJobStatus.PAUSED.value, ImportJobStatus.FAILED_RETRYABLE.value}:
            raise SceneMapError("INVALID_STATE", "只有已中断或可重试失败的导入任务可以继续写入")
        self.repo.mark_started(
            job,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            reset_progress=job.status != ImportJobStatus.PAUSED.value,
        )
        self.db.commit()
        self._spawn_worker(job.job_code, actor=actor, request_context=request_context)
        return self.detail(job_code)

    def pause(self, job_code: str, *, actor: ProjectActor) -> ImportJobDetail:
        job = self._require_job(job_code)
        if job.status == ImportJobStatus.RUNNING.value:
            self.repo.mark_paused(job, actor_id=actor.user_id, actor_name=actor.display_name)
            self.db.commit()
        return self.detail(job_code)

    def reset_write(self, job_code: str, *, actor: ProjectActor) -> ImportJobDetail:
        job = self._require_job(job_code)
        if job.status in {ImportJobStatus.RESETTING.value, ImportJobStatus.CANCELLING.value}:
            return self._to_detail(job)
        if job.status == ImportJobStatus.RUNNING.value or (
            job.status == ImportJobStatus.PAUSED.value and is_worker_running(job.job_code)
        ):
            self.repo.mark_resetting(job, actor_id=actor.user_id, actor_name=actor.display_name)
        elif job.status in {
            ImportJobStatus.PAUSED.value,
            ImportJobStatus.FAILED_RETRYABLE.value,
            ImportJobStatus.RESETTING.value,
        }:
            self.repo.mark_validated(job, actor_id=actor.user_id, actor_name=actor.display_name)
        self.db.commit()
        return self.detail(job_code)

    def cancel(self, job_code: str, *, actor: ProjectActor) -> ImportJobDetail:
        job = self._require_job(job_code)
        if job.status in {
            ImportJobStatus.SUCCEEDED.value,
            ImportJobStatus.FAILED.value,
            ImportJobStatus.CANCELLED.value,
        }:
            return self._to_detail(job)
        if job.status in {
            ImportJobStatus.VALIDATING.value,
            ImportJobStatus.RUNNING.value,
            ImportJobStatus.RESETTING.value,
        } or (job.status == ImportJobStatus.PAUSED.value and is_worker_running(job.job_code)):
            self.repo.mark_cancelling(job, actor_id=actor.user_id, actor_name=actor.display_name)
        else:
            self.repo.mark_cancelled(job)
        self.db.commit()
        return self.detail(job_code)

    def _prepare_file(self, *args, **kwargs) -> PreparedImportRows:
        return prepare_file(self.db, *args, **kwargs)

    def _prepare_rows(self, *args, **kwargs) -> PreparedImportRows:
        return prepare_rows(self.db, *args, **kwargs)

    def _create_job_if_valid(
        self,
        import_type: str,
        *,
        project_id: int,
        source_filename: str,
        actor: ProjectActor,
        prepared: PreparedImportRows,
    ) -> ImportJobValidateResult:
        return create_job_if_valid(
            self.db,
            self.repo,
            import_type,
            project_id=project_id,
            source_filename=source_filename,
            actor=actor,
            prepared=prepared,
        )

    def _spawn_validation_worker(self, *args, **kwargs) -> None:
        spawn_validation_worker(*args, **kwargs)

    def _spawn_worker(self, *args, **kwargs) -> None:
        spawn_worker(*args, **kwargs)

    def _ensure_job_startable(self, job: ImportJob) -> None:
        if job.status != ImportJobStatus.VALIDATED.value:
            raise SceneMapError("INVALID_STATE", "只有已校验的导入任务可以启动写入")

    def _require_job(self, job_code: str) -> ImportJob:
        job = self.repo.get_by_code(job_code)
        if job is None:
            raise SceneMapError("NOT_FOUND", "导入任务不存在", status_code=404)
        return job

    def _to_detail(self, job: ImportJob) -> ImportJobDetail:
        return job_detail(job)

    @staticmethod
    def _type_label(import_type: str) -> str:
        return import_type_label(import_type)

    @staticmethod
    def _status_label(status: str) -> str:
        return import_status_label(status)
