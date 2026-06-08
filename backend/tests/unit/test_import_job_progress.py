from __future__ import annotations

from uuid import uuid4

from app.db import SessionLocal
from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob
from app.services.import_job.progress import (
    update_job_progress,
    update_validation_progress,
    write_progress_notifier,
)


def test_import_job_progress_does_not_regress_after_resume() -> None:
    job_code = f"IMP-test-progress-{uuid4().hex}"
    with SessionLocal() as db:
        db.add(
            ImportJob(
                job_code=job_code,
                import_type=ImportJobType.STANDARD_RULE.value,
                project_id=1,
                source_filename="standard_rules.xlsx",
                status=ImportJobStatus.RUNNING.value,
                total_rows=10,
                valid_rows=10,
                processed_rows=6,
                succeeded_rows=0,
                error_count=0,
                warning_count=0,
                errors=[],
                warnings=[],
                result_summary={},
                message="正在写入数据，已处理 6 行",
                created_by_id="mock-user-admin",
                created_by="管理员用户",
                updated_by_id="mock-user-admin",
                updated_by="管理员用户",
            )
        )
        db.commit()

    try:
        update_job_progress(job_code, 2)
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one()
            assert job.processed_rows == 6
            assert job.message == "正在写入数据，已处理 6 行"

        update_job_progress(job_code, 7)
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one()
            assert job.processed_rows == 7
            assert job.message == "正在写入数据，已处理 7 行"
    finally:
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one_or_none()
            if job is not None:
                db.delete(job)
                db.commit()


def test_import_job_validation_progress_uses_validation_status_only() -> None:
    job_code = f"IMP-test-validation-progress-{uuid4().hex}"
    with SessionLocal() as db:
        db.add(
            ImportJob(
                job_code=job_code,
                import_type=ImportJobType.STANDARD_RULE.value,
                project_id=1,
                source_filename="standard_rules.xlsx",
                status=ImportJobStatus.VALIDATING.value,
                total_rows=0,
                valid_rows=0,
                processed_rows=0,
                succeeded_rows=0,
                error_count=0,
                warning_count=0,
                errors=[],
                warnings=[],
                result_summary={},
                message="正在读取文件，请稍候",
                created_by_id="mock-user-admin",
                created_by="管理员用户",
                updated_by_id="mock-user-admin",
                updated_by="管理员用户",
            )
        )
        db.commit()

    try:
        update_validation_progress(job_code, total_rows=2000, processed_rows=840)
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one()
            assert job.total_rows == 2000
            assert job.processed_rows == 840
            assert job.message == "正在校验数据，已校验 840 行"

        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one()
            job.status = ImportJobStatus.VALIDATED.value
            job.processed_rows = 0
            db.commit()

        update_validation_progress(job_code, total_rows=2000, processed_rows=1200)
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one()
            assert job.processed_rows == 0
    finally:
        with SessionLocal() as db:
            job = db.query(ImportJob).filter(ImportJob.job_code == job_code).one_or_none()
            if job is not None:
                db.delete(job)
                db.commit()


def test_write_progress_notifier_reports_in_small_batches_and_final_row() -> None:
    calls: list[tuple[str, int]] = []
    notify = write_progress_notifier(
        "IMP-test-progress-batch",
        3000,
        updater=lambda job_code, processed: calls.append((job_code, processed)),
    )

    for processed in range(1, 3001):
        notify(processed)

    assert calls[0] == ("IMP-test-progress-batch", 60)
    assert calls[-1] == ("IMP-test-progress-batch", 3000)
    assert len(calls) == 50
    assert [processed for _job_code, processed in calls[:4]] == [60, 120, 180, 240]
