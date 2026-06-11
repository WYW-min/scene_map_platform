from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.imports import ImportJob, ImportJobItem
from app.models.time import utc_now


class ImportJobRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add_job(self, job: ImportJob) -> ImportJob:
        self.db.add(job)
        self.db.flush()
        return job

    def add_items(
        self, job: ImportJob, rows: list[dict[str, Any]], source_row_numbers: list[int]
    ) -> None:
        for index, row in enumerate(rows, start=1):
            self.db.add(
                ImportJobItem(
                    job_id=job.id,
                    item_order=index,
                    source_row_number=source_row_numbers[index - 1]
                    if index - 1 < len(source_row_numbers)
                    else 0,
                    status="validated",
                    payload=row,
                    error_message="",
                )
            )

    def get_by_code(self, job_code: str) -> ImportJob | None:
        return self.db.scalar(select(ImportJob).where(ImportJob.job_code == job_code))

    def list_items(self, job_id: int) -> list[ImportJobItem]:
        return list(
            self.db.scalars(
                select(ImportJobItem)
                .where(ImportJobItem.job_id == job_id)
                .order_by(ImportJobItem.item_order.asc())
            ).all()
        )

    def delete_job(self, job: ImportJob) -> None:
        self.db.delete(job)

    def delete_mock_jobs(self) -> None:
        job_ids = list(
            self.db.scalars(
                select(ImportJob.id).where(ImportJob.created_by_id.like("mock-user-%"))
            ).all()
        )
        if not job_ids:
            return
        self.db.execute(delete(ImportJobItem).where(ImportJobItem.job_id.in_(job_ids)))
        self.db.execute(delete(ImportJob).where(ImportJob.id.in_(job_ids)))

    def delete_items(self, job: ImportJob) -> None:
        self.db.execute(delete(ImportJobItem).where(ImportJobItem.job_id == job.id))

    def mark_validating(self, job: ImportJob, *, actor_id: str, actor_name: str) -> None:
        job.status = "validating"
        job.total_rows = 0
        job.valid_rows = 0
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.error_count = 0
        job.warning_count = 0
        job.errors = []
        job.warnings = []
        job.result_summary = {}
        job.message = "正在读取文件，请稍候"
        job.started_at = utc_now()
        job.completed_at = None
        job.cancel_requested_at = None
        job.updated_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def update_validation_progress(
        self, job: ImportJob, *, total_rows: int, processed_rows: int
    ) -> None:
        job.total_rows = max(total_rows, 0)
        job.processed_rows = min(max(processed_rows, 0), job.total_rows)
        job.message = f"正在校验数据，已校验 {job.processed_rows} 行"
        job.updated_at = utc_now()

    def mark_validation_rejected(
        self,
        job: ImportJob,
        *,
        total_rows: int,
        valid_rows: int,
        errors: list[dict[str, Any]],
        warnings: list[dict[str, Any]],
    ) -> None:
        job.status = "validation_rejected"
        job.total_rows = total_rows
        job.valid_rows = valid_rows
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.error_count = len(errors)
        job.warning_count = len(warnings)
        job.errors = errors
        job.warnings = warnings
        job.result_summary = {}
        job.message = "导入校验未通过，请修正后重新上传校验"
        job.completed_at = utc_now()
        job.updated_at = utc_now()

    def mark_validation_error(self, job: ImportJob, *, message: str) -> None:
        job.status = "validation_error"
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.error_count = 1
        job.errors = [{"row_number": 0, "field": "导入任务", "message": message}]
        job.result_summary = {}
        job.message = message
        job.completed_at = utc_now()
        job.updated_at = utc_now()

    def mark_validation_passed(
        self,
        job: ImportJob,
        *,
        total_rows: int,
        valid_rows: int,
        errors: list[dict[str, Any]],
        warnings: list[dict[str, Any]],
        actor_id: str,
        actor_name: str,
    ) -> None:
        job.status = "validated"
        job.total_rows = total_rows
        job.valid_rows = valid_rows
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.error_count = len(errors)
        job.warning_count = len(warnings)
        job.errors = errors
        job.warnings = warnings
        job.result_summary = {}
        job.message = "导入校验通过，等待写入"
        job.started_at = None
        job.completed_at = None
        job.cancel_requested_at = None
        job.updated_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def mark_started(
        self,
        job: ImportJob,
        *,
        actor_id: str,
        actor_name: str,
        reset_progress: bool = True,
    ) -> None:
        job.status = "running"
        if reset_progress:
            job.processed_rows = 0
            job.succeeded_rows = 0
        job.message = "正在写入数据"
        job.started_at = utc_now()
        job.completed_at = None
        job.cancel_requested_at = None
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def mark_paused(self, job: ImportJob, *, actor_id: str, actor_name: str) -> None:
        job.status = "paused"
        job.message = "导入任务已中断，可继续写入"
        job.completed_at = utc_now()
        job.updated_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def mark_resetting(self, job: ImportJob, *, actor_id: str, actor_name: str) -> None:
        job.status = "resetting"
        job.message = "正在取消当前写入"
        job.cancel_requested_at = utc_now()
        job.updated_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def mark_validated(self, job: ImportJob, *, actor_id: str, actor_name: str) -> None:
        job.status = "validated"
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.error_count = 0
        job.errors = []
        job.result_summary = {}
        job.message = "导入校验通过，等待写入"
        job.started_at = None
        job.completed_at = None
        job.cancel_requested_at = None
        job.updated_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def mark_cancelling(self, job: ImportJob, *, actor_id: str, actor_name: str) -> None:
        job.status = "cancelling"
        job.message = "正在取消导入任务"
        job.cancel_requested_at = utc_now()
        job.updated_by_id = actor_id
        job.updated_by = actor_name

    def update_progress(self, job: ImportJob, *, processed_rows: int, message: str = "") -> None:
        job.processed_rows = min(max(processed_rows, 0), job.total_rows)
        if message:
            job.message = message
        job.updated_at = utc_now()

    def mark_succeeded(
        self, job: ImportJob, *, result_summary: dict[str, Any], message: str
    ) -> None:
        job.status = "succeeded"
        job.processed_rows = job.total_rows
        job.succeeded_rows = job.total_rows
        job.result_summary = result_summary
        job.message = message
        job.completed_at = utc_now()
        job.updated_at = utc_now()

    def mark_failed_retryable(self, job: ImportJob, *, error: dict[str, Any], message: str) -> None:
        job.status = "failed_retryable"
        job.errors = [error]
        job.error_count = 1
        job.message = message
        job.completed_at = utc_now()
        job.updated_at = utc_now()

    def mark_failed(self, job: ImportJob, *, error: dict[str, Any], message: str) -> None:
        job.status = "failed"
        job.errors = [error]
        job.error_count = 1
        job.message = message
        job.completed_at = utc_now()
        job.updated_at = utc_now()

    def mark_cancelled(self, job: ImportJob, *, message: str = "导入任务已取消") -> None:
        job.status = "cancelled"
        job.processed_rows = 0
        job.succeeded_rows = 0
        job.message = message
        job.completed_at = utc_now()
        job.updated_at = utc_now()
