from __future__ import annotations

from app.core.exceptions import SceneMapError
from app.db import SessionLocal
from app.domains.enums import ImportJobStatus
from app.repositories.import_jobs import ImportJobRepository
from app.services.import_job.preparation import row_payload, source_row_numbers
from app.services.import_job.types import PreparedImportRows
from app.services.project import ProjectActor


def mark_validation_finished(
    job_code: str, *, actor: ProjectActor, prepared: PreparedImportRows
) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        if job.status in {ImportJobStatus.CANCELLING.value, ImportJobStatus.CANCELLED.value}:
            repo.mark_cancelled(job, message="导入校验已取消")
            db.commit()
            return
        result = dict(prepared.result)
        total_rows = int(result["summary"]["total"])
        valid_rows = int(result["summary"]["valid"])
        errors = list(result["errors"])
        warnings = list(result["warnings"])
        repo.delete_items(job)
        if result["valid"]:
            repo.mark_validation_passed(
                job,
                total_rows=total_rows,
                valid_rows=valid_rows,
                errors=errors,
                warnings=warnings,
                actor_id=actor.user_id,
                actor_name=actor.display_name,
            )
            repo.add_items(
                job,
                rows=[row_payload(row) for row in prepared.rows],
                source_row_numbers=source_row_numbers(prepared.rows),
            )
        else:
            repo.mark_validation_rejected(
                job,
                total_rows=total_rows,
                valid_rows=valid_rows,
                errors=errors,
                warnings=warnings,
            )
        db.commit()


def mark_job_succeeded(job_code: str, result: dict) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        repo.mark_succeeded(job, result_summary=result, message="导入任务写入完成")
        db.commit()


def mark_job_cancelled(job_code: str, *, message: str = "导入任务已取消") -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        repo.mark_cancelled(job, message=message)
        db.commit()


def mark_job_paused(job_code: str, actor: ProjectActor) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        if job.status == ImportJobStatus.RESETTING.value:
            repo.mark_validated(job, actor_id=actor.user_id, actor_name=actor.display_name)
            db.commit()
            return
        if job.status in {ImportJobStatus.CANCELLING.value, ImportJobStatus.CANCELLED.value}:
            repo.mark_cancelled(job)
            db.commit()
            return
        repo.mark_paused(job, actor_id=actor.user_id, actor_name=actor.display_name)
        db.commit()


def mark_job_validated(job_code: str, actor: ProjectActor) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        if job.status in {ImportJobStatus.CANCELLING.value, ImportJobStatus.CANCELLED.value}:
            repo.mark_cancelled(job)
            db.commit()
            return
        repo.mark_validated(job, actor_id=actor.user_id, actor_name=actor.display_name)
        db.commit()


def mark_job_failed_retryable(job_code: str, exc: SceneMapError) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        repo.mark_failed_retryable(
            job,
            error={"row_number": 0, "field": "导入任务", "message": exc.message},
            message=exc.message,
        )
        db.commit()


def mark_validation_error(job_code: str, message: str) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None:
            return
        if job.status in {ImportJobStatus.CANCELLING.value, ImportJobStatus.CANCELLED.value}:
            repo.mark_cancelled(job, message="导入校验已取消")
        else:
            repo.mark_validation_error(job, message=message)
        db.commit()
