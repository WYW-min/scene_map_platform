from __future__ import annotations

from collections.abc import Callable, Iterator
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.core.exceptions import SceneMapError
from app.db import SessionLocal
from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob
from app.services.import_job import ImportJobService
from app.services.import_job.runtime import RUNNING_JOBS as _RUNNING_JOBS
from app.services.import_job.runtime import RUNNING_JOBS_LOCK as _RUNNING_JOBS_LOCK
from app.services.import_job.workers import WriteControlChecker
from app.services.import_job.transitions import mark_job_paused as _mark_job_paused
from app.services.import_job.transitions import mark_job_validated as _mark_job_validated
from app.services.import_job.transitions import mark_validation_error as _mark_validation_error
from app.services.import_job.transitions import (
    mark_validation_finished as _mark_validation_finished,
)
from app.services.import_job.types import PreparedImportRows
from app.services.project import ProjectActor
from app.schemas.standard_rules import StandardRuleImportRow


ACTOR = ProjectActor(user_id="mock-user-admin", display_name="管理员用户", role_codes=("admin",))


@pytest.fixture
def import_job_factory() -> Iterator[Callable[..., str]]:
    job_codes: list[str] = []

    def create_job(
        *,
        status: ImportJobStatus,
        processed_rows: int = 0,
        succeeded_rows: int = 0,
        message: str = "",
    ) -> str:
        job_code = f"IMP-test-state-{uuid4().hex}"
        job_codes.append(job_code)
        with SessionLocal() as db:
            db.add(
                ImportJob(
                    job_code=job_code,
                    import_type=ImportJobType.STANDARD_RULE.value,
                    project_id=1,
                    source_filename="standard_rules.xlsx",
                    status=status.value,
                    total_rows=10,
                    valid_rows=10,
                    processed_rows=processed_rows,
                    succeeded_rows=succeeded_rows,
                    error_count=0,
                    warning_count=0,
                    errors=[],
                    warnings=[],
                    result_summary={},
                    message=message or status.value,
                    created_by_id=ACTOR.user_id,
                    created_by=ACTOR.display_name,
                    updated_by_id=ACTOR.user_id,
                    updated_by=ACTOR.display_name,
                )
            )
            db.commit()
        return job_code

    yield create_job

    with _RUNNING_JOBS_LOCK:
        for job_code in job_codes:
            _RUNNING_JOBS.discard(job_code)
    with SessionLocal() as db:
        db.execute(delete(ImportJob).where(ImportJob.job_code.in_(job_codes)))
        db.commit()


def load_job(job_code: str) -> ImportJob:
    with SessionLocal() as db:
        return db.query(ImportJob).filter(ImportJob.job_code == job_code).one()


def make_rule_row() -> StandardRuleImportRow:
    return StandardRuleImportRow(
        project_id=1,
        level_1_name="售前咨询",
        level_2_name="产品咨询",
        level_3_name="规格参数咨询",
        rule_name="导入规则",
        rule_type="确定性",
        item_order=1,
        source_field_name="print_content",
        operator="包含",
        compare_value="物流",
        weight=100,
        logic_relation="",
        reference_text="",
        source_row_number=2,
    )


def test_import_job_start_validation_creates_validating_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ImportJobService, "_spawn_validation_worker", lambda *args, **kwargs: None)
    with SessionLocal() as db:
        detail = ImportJobService(db).start_validation_file(
            ImportJobType.STANDARD_RULE.value,
            project_id=1,
            content=b"content",
            filename="standard_rules.xlsx",
            actor=ACTOR,
        )

    try:
        assert detail.status == ImportJobStatus.VALIDATING.value
        assert detail.status_label == "校验中"
        job = load_job(detail.job_code)
        assert job.status == ImportJobStatus.VALIDATING.value
        assert job.message == "正在读取文件，请稍候"
    finally:
        with SessionLocal() as db:
            db.execute(delete(ImportJob).where(ImportJob.job_code == detail.job_code))
            db.commit()


def test_import_job_validation_finished_marks_passed_and_rejected_states(
    import_job_factory: Callable[..., str],
) -> None:
    passed_job_code = import_job_factory(status=ImportJobStatus.VALIDATING)
    _mark_validation_finished(
        passed_job_code,
        actor=ACTOR,
        prepared=PreparedImportRows(
            result={
                "valid": True,
                "errors": [],
                "warnings": [],
                "summary": {"total": 1, "valid": 1},
            },
            rows=[make_rule_row()],
            source_row_numbers=[2],
        ),
    )
    passed_job = load_job(passed_job_code)
    assert passed_job.status == ImportJobStatus.VALIDATED.value
    assert passed_job.total_rows == 1
    assert passed_job.valid_rows == 1
    assert passed_job.message == "导入校验通过，等待写入"

    rejected_job_code = import_job_factory(status=ImportJobStatus.VALIDATING)
    _mark_validation_finished(
        rejected_job_code,
        actor=ACTOR,
        prepared=PreparedImportRows(
            result={
                "valid": False,
                "errors": [{"row_number": 2, "field": "规则项字段", "message": "规则项字段不存在"}],
                "warnings": [],
                "summary": {"total": 1, "valid": 0},
            },
            rows=[],
            source_row_numbers=[],
        ),
    )
    rejected_job = load_job(rejected_job_code)
    assert rejected_job.status == ImportJobStatus.VALIDATION_REJECTED.value
    assert rejected_job.total_rows == 1
    assert rejected_job.valid_rows == 0
    assert rejected_job.error_count == 1
    assert rejected_job.message == "导入校验未通过，请修正后重新上传校验"


def test_import_job_validation_error_and_cancel_states(
    import_job_factory: Callable[..., str],
) -> None:
    error_job_code = import_job_factory(status=ImportJobStatus.VALIDATING)
    _mark_validation_error(error_job_code, "导入校验异常，请稍后重试")
    error_job = load_job(error_job_code)
    assert error_job.status == ImportJobStatus.VALIDATION_ERROR.value
    assert error_job.error_count == 1
    assert error_job.message == "导入校验异常，请稍后重试"

    cancelling_job_code = import_job_factory(status=ImportJobStatus.VALIDATING)
    with SessionLocal() as db:
        detail = ImportJobService(db).cancel(cancelling_job_code, actor=ACTOR)
    assert detail.status == ImportJobStatus.CANCELLING.value

    _mark_validation_finished(
        cancelling_job_code,
        actor=ACTOR,
        prepared=PreparedImportRows(
            result={
                "valid": True,
                "errors": [],
                "warnings": [],
                "summary": {"total": 1, "valid": 1},
            },
            rows=[make_rule_row()],
            source_row_numbers=[2],
        ),
    )
    cancelled_job = load_job(cancelling_job_code)
    assert cancelled_job.status == ImportJobStatus.CANCELLED.value
    assert cancelled_job.message == "导入校验已取消"


def test_import_job_start_only_allows_validated_jobs(
    import_job_factory: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ImportJobService, "_spawn_worker", lambda *args, **kwargs: None)
    job_code = import_job_factory(status=ImportJobStatus.VALIDATED)

    with SessionLocal() as db:
        detail = ImportJobService(db).start(job_code, actor=ACTOR, request_context=None)

    assert detail.status == ImportJobStatus.RUNNING.value
    job = load_job(job_code)
    assert job.status == ImportJobStatus.RUNNING.value
    assert job.processed_rows == 0
    assert job.started_at is not None

    paused_job_code = import_job_factory(status=ImportJobStatus.PAUSED)
    with SessionLocal() as db:
        with pytest.raises(SceneMapError) as exc_info:
            ImportJobService(db).start(paused_job_code, actor=ACTOR, request_context=None)

    assert exc_info.value.code == "INVALID_STATE"


def test_import_job_resume_keeps_paused_progress_and_resets_retryable_progress(
    import_job_factory: Callable[..., str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ImportJobService, "_spawn_worker", lambda *args, **kwargs: None)
    paused_job_code = import_job_factory(
        status=ImportJobStatus.PAUSED,
        processed_rows=6,
        succeeded_rows=0,
        message="导入任务已中断，可继续写入",
    )

    with SessionLocal() as db:
        paused_detail = ImportJobService(db).resume(
            paused_job_code, actor=ACTOR, request_context=None
        )

    assert paused_detail.status == ImportJobStatus.RUNNING.value
    assert paused_detail.processed_rows == 6

    failed_job_code = import_job_factory(
        status=ImportJobStatus.FAILED_RETRYABLE,
        processed_rows=6,
        succeeded_rows=2,
        message="导入任务写入失败",
    )

    with SessionLocal() as db:
        failed_detail = ImportJobService(db).resume(
            failed_job_code, actor=ACTOR, request_context=None
        )

    assert failed_detail.status == ImportJobStatus.RUNNING.value
    assert failed_detail.processed_rows == 0
    assert failed_detail.succeeded_rows == 0


def test_import_job_pause_only_changes_running_jobs(import_job_factory: Callable[..., str]) -> None:
    running_job_code = import_job_factory(status=ImportJobStatus.RUNNING, processed_rows=4)

    with SessionLocal() as db:
        running_detail = ImportJobService(db).pause(running_job_code, actor=ACTOR)

    assert running_detail.status == ImportJobStatus.PAUSED.value
    assert running_detail.processed_rows == 4
    assert load_job(running_job_code).message == "导入任务已中断，可继续写入"

    validated_job_code = import_job_factory(status=ImportJobStatus.VALIDATED)
    with SessionLocal() as db:
        validated_detail = ImportJobService(db).pause(validated_job_code, actor=ACTOR)

    assert validated_detail.status == ImportJobStatus.VALIDATED.value


def test_import_job_reset_write_returns_to_validated_after_running_worker_finishes(
    import_job_factory: Callable[..., str],
) -> None:
    job_code = import_job_factory(
        status=ImportJobStatus.RUNNING,
        processed_rows=6,
        message="正在写入数据，已处理 6 行",
    )

    with SessionLocal() as db:
        detail = ImportJobService(db).reset_write(job_code, actor=ACTOR)

    assert detail.status == ImportJobStatus.RESETTING.value
    assert detail.processed_rows == 6

    _mark_job_validated(job_code, ACTOR)

    job = load_job(job_code)
    assert job.status == ImportJobStatus.VALIDATED.value
    assert job.processed_rows == 0
    assert job.succeeded_rows == 0
    assert job.message == "导入校验通过，等待写入"


def test_import_job_reset_write_handles_paused_retryable_and_resetting_states(
    import_job_factory: Callable[..., str],
) -> None:
    paused_job_code = import_job_factory(status=ImportJobStatus.PAUSED, processed_rows=4)
    with SessionLocal() as db:
        paused_detail = ImportJobService(db).reset_write(paused_job_code, actor=ACTOR)

    assert paused_detail.status == ImportJobStatus.VALIDATED.value
    assert paused_detail.processed_rows == 0

    retryable_job_code = import_job_factory(
        status=ImportJobStatus.FAILED_RETRYABLE, processed_rows=5
    )
    with SessionLocal() as db:
        retryable_detail = ImportJobService(db).reset_write(retryable_job_code, actor=ACTOR)

    assert retryable_detail.status == ImportJobStatus.VALIDATED.value
    assert retryable_detail.processed_rows == 0

    resetting_job_code = import_job_factory(
        status=ImportJobStatus.RESETTING,
        processed_rows=6,
        message="正在取消当前写入",
    )
    with SessionLocal() as db:
        resetting_detail = ImportJobService(db).reset_write(resetting_job_code, actor=ACTOR)

    assert resetting_detail.status == ImportJobStatus.RESETTING.value
    assert resetting_detail.processed_rows == 6
    assert load_job(resetting_job_code).message == "正在取消当前写入"


def test_import_job_reset_write_keeps_paused_worker_in_resetting(
    import_job_factory: Callable[..., str],
) -> None:
    job_code = import_job_factory(status=ImportJobStatus.PAUSED, processed_rows=5)
    with _RUNNING_JOBS_LOCK:
        _RUNNING_JOBS.add(job_code)

    with SessionLocal() as db:
        detail = ImportJobService(db).reset_write(job_code, actor=ACTOR)

    assert detail.status == ImportJobStatus.RESETTING.value
    assert detail.processed_rows == 5


def test_import_job_cancel_transitions_for_pending_running_and_terminal_jobs(
    import_job_factory: Callable[..., str],
) -> None:
    validated_job_code = import_job_factory(status=ImportJobStatus.VALIDATED, processed_rows=3)
    with SessionLocal() as db:
        validated_detail = ImportJobService(db).cancel(validated_job_code, actor=ACTOR)

    assert validated_detail.status == ImportJobStatus.CANCELLED.value
    assert validated_detail.processed_rows == 0

    running_job_code = import_job_factory(status=ImportJobStatus.RUNNING, processed_rows=6)
    with SessionLocal() as db:
        running_detail = ImportJobService(db).cancel(running_job_code, actor=ACTOR)

    assert running_detail.status == ImportJobStatus.CANCELLING.value
    assert running_detail.processed_rows == 6

    paused_job_code = import_job_factory(status=ImportJobStatus.PAUSED, processed_rows=4)
    with SessionLocal() as db:
        paused_detail = ImportJobService(db).cancel(paused_job_code, actor=ACTOR)

    assert paused_detail.status == ImportJobStatus.CANCELLED.value
    assert paused_detail.processed_rows == 0

    succeeded_job_code = import_job_factory(
        status=ImportJobStatus.SUCCEEDED, processed_rows=10, succeeded_rows=10
    )
    with SessionLocal() as db:
        succeeded_detail = ImportJobService(db).cancel(succeeded_job_code, actor=ACTOR)

    assert succeeded_detail.status == ImportJobStatus.SUCCEEDED.value
    assert succeeded_detail.processed_rows == 10


def test_import_job_worker_marks_pending_cancel_and_reset_to_final_states(
    import_job_factory: Callable[..., str],
) -> None:
    reset_job_code = import_job_factory(status=ImportJobStatus.RESETTING, processed_rows=6)
    _mark_job_paused(reset_job_code, ACTOR)
    reset_job = load_job(reset_job_code)
    assert reset_job.status == ImportJobStatus.VALIDATED.value
    assert reset_job.processed_rows == 0

    cancel_job_code = import_job_factory(status=ImportJobStatus.CANCELLING, processed_rows=6)
    _mark_job_validated(cancel_job_code, ACTOR)
    cancel_job = load_job(cancel_job_code)
    assert cancel_job.status == ImportJobStatus.CANCELLED.value
    assert cancel_job.processed_rows == 0


def test_write_control_checker_checks_in_small_batches_and_can_force_check() -> None:
    checked: list[str] = []
    checker = WriteControlChecker(
        "IMP-test-control",
        total_rows=3000,
        min_interval_seconds=9999,
        checker=lambda job_code: checked.append(job_code),
    )

    for _ in range(60):
        checker.check()
    assert checked == ["IMP-test-control"]

    checker.check()
    assert checked == ["IMP-test-control", "IMP-test-control"]

    for _ in range(10):
        checker.check()
    assert checked == ["IMP-test-control", "IMP-test-control"]

    checker.force_check()
    assert checked == ["IMP-test-control", "IMP-test-control", "IMP-test-control"]
