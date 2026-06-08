from __future__ import annotations

from collections.abc import Callable

from app.db import SessionLocal
from app.domains.enums import ImportJobStatus
from app.repositories.import_jobs import ImportJobRepository
from app.services.import_job.types import ValidationProgressCallback


def update_job_progress(job_code: str, processed: int) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None or job.status != ImportJobStatus.RUNNING.value:
            return
        displayed_processed = max(job.processed_rows, processed)
        repo.update_progress(
            job,
            processed_rows=displayed_processed,
            message=f"正在写入数据，已处理 {displayed_processed} 行",
        )
        db.commit()


def write_progress_notifier(
    job_code: str,
    total_rows: int,
    *,
    updater: Callable[[str, int], None] = update_job_progress,
) -> Callable[[int], None]:
    clean_total = max(total_rows, 0)
    min_step = max(1, clean_total // 50) if clean_total > 0 else 1
    last_reported = 0

    def notify(processed_rows: int) -> None:
        nonlocal last_reported
        clean_processed = max(processed_rows, 0)
        if clean_total > 0:
            clean_processed = min(clean_processed, clean_total)
        if (
            clean_processed == 0
            or (clean_total > 0 and clean_processed >= clean_total)
            or clean_processed - last_reported >= min_step
        ):
            updater(job_code, clean_processed)
            last_reported = clean_processed

    return notify


def validation_progress_notifier(job_code: str) -> ValidationProgressCallback:
    last_reported = -1
    min_step = 1

    def notify(total_rows: int, processed_rows: int) -> None:
        nonlocal last_reported, min_step
        clean_total = max(total_rows, 0)
        clean_processed = min(max(processed_rows, 0), clean_total)
        if clean_total > 0:
            min_step = max(1, clean_total // 50)
        if (
            clean_processed == 0
            or clean_processed >= clean_total
            or clean_processed - last_reported >= min_step
        ):
            update_validation_progress(
                job_code,
                total_rows=clean_total,
                processed_rows=clean_processed,
            )
            last_reported = clean_processed

    return notify


def update_validation_progress(job_code: str, *, total_rows: int, processed_rows: int) -> None:
    with SessionLocal() as db:
        repo = ImportJobRepository(db)
        job = repo.get_by_code(job_code)
        if job is None or job.status != ImportJobStatus.VALIDATING.value:
            return
        repo.update_validation_progress(
            job,
            total_rows=total_rows,
            processed_rows=processed_rows,
        )
        db.commit()
