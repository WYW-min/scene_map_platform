from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob, ImportJobItem
from app.models.time import utc_now
from app.services.import_job.cleanup import (
    ImportJobItemCleanupConfig,
    ImportJobItemCleanupResult,
    cleanup_import_job_items_once,
    run_import_job_item_cleanup_loop,
    stop_import_job_item_cleanup_task,
)


@pytest.fixture
def cleanup_db() -> Iterator["CleanupTestDb"]:
    db = CleanupTestDb()
    try:
        yield db
    finally:
        db.dispose()


class CleanupTestDb:
    def __init__(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        ImportJob.__table__.create(self.engine)
        ImportJobItem.__table__.create(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        with self.session_factory() as db:
            yield db

    def dispose(self) -> None:
        self.engine.dispose()

    def create_job(
        self,
        *,
        status: ImportJobStatus,
        item_count: int,
        completed_days_ago: int | None = None,
        updated_days_ago: int = 0,
    ) -> str:
        now = utc_now()
        job_code = f"IMP-test-cleanup-{uuid4().hex}"
        completed_at = None
        if completed_days_ago is not None:
            completed_at = now - timedelta(days=completed_days_ago)
        updated_at = now - timedelta(days=updated_days_ago)
        with self.session_factory() as db:
            job = ImportJob(
                job_code=job_code,
                import_type=ImportJobType.STANDARD_RULE.value,
                project_id=1,
                source_filename="standard_rules.xlsx",
                status=status.value,
                total_rows=item_count,
                valid_rows=item_count,
                processed_rows=0,
                succeeded_rows=0,
                error_count=0,
                warning_count=0,
                errors=[],
                warnings=[],
                result_summary={},
                message=status.value,
                created_by_id="mock-user-admin",
                created_by="管理员用户",
                updated_by_id="mock-user-admin",
                updated_by="管理员用户",
                completed_at=completed_at,
                created_at=updated_at,
                updated_at=updated_at,
            )
            db.add(job)
            db.flush()
            for index in range(1, item_count + 1):
                db.add(
                    ImportJobItem(
                        job_id=job.id,
                        item_order=index,
                        source_row_number=index + 1,
                        status="validated",
                        payload={"rule_name": f"规则{index}"},
                        error_message="",
                        created_at=updated_at,
                        updated_at=updated_at,
                    )
                )
            db.commit()
        return job_code

    def item_count_for_job(self, job_code: str) -> int:
        with self.session_factory() as db:
            return int(
                db.scalar(
                    select(func.count())
                    .select_from(ImportJobItem)
                    .join(ImportJob, ImportJob.id == ImportJobItem.job_id)
                    .where(ImportJob.job_code == job_code)
                )
                or 0
            )

    def job_exists(self, job_code: str) -> bool:
        with self.session_factory() as db:
            return db.scalar(select(ImportJob.id).where(ImportJob.job_code == job_code)) is not None


def cleanup_config(*, retention_days: int = 7, **overrides) -> ImportJobItemCleanupConfig:
    values = {
        "enabled": True,
        "scan_interval": "1H",
        "scan_interval_seconds": 3600,
        "finished_item_retention": f"{retention_days}D",
        "finished_item_retention_seconds": retention_days * 24 * 60 * 60,
        "job_batch_limit": 50,
    }
    values.update(overrides)
    return ImportJobItemCleanupConfig(**values)


def test_import_job_item_cleanup_deletes_only_expired_terminal_items(
    cleanup_db: CleanupTestDb,
) -> None:
    expired_terminal_job = cleanup_db.create_job(
        status=ImportJobStatus.SUCCEEDED,
        item_count=2,
        completed_days_ago=8,
        updated_days_ago=8,
    )
    recent_terminal_job = cleanup_db.create_job(
        status=ImportJobStatus.SUCCEEDED,
        item_count=2,
        completed_days_ago=1,
        updated_days_ago=1,
    )
    active_job = cleanup_db.create_job(
        status=ImportJobStatus.RUNNING,
        item_count=2,
        updated_days_ago=30,
    )

    result = cleanup_import_job_items_once(
        cleanup_config(retention_days=7),
        session_scope_factory=cleanup_db.session_scope,
        lock_enabled=False,
    )

    assert result.status == "success"
    assert result.candidate_job_count == 1
    assert result.cleaned_job_count == 1
    assert result.deleted_item_count == 2
    assert cleanup_db.item_count_for_job(expired_terminal_job) == 0
    assert cleanup_db.item_count_for_job(recent_terminal_job) == 2
    assert cleanup_db.item_count_for_job(active_job) == 2
    assert cleanup_db.job_exists(expired_terminal_job)


def test_import_job_item_cleanup_keeps_recent_terminal_and_active_jobs(
    cleanup_db: CleanupTestDb,
) -> None:
    recent_terminal_job = cleanup_db.create_job(
        status=ImportJobStatus.VALIDATION_REJECTED,
        item_count=3,
        completed_days_ago=0,
    )
    active_job = cleanup_db.create_job(
        status=ImportJobStatus.VALIDATED,
        item_count=2,
    )

    result = cleanup_import_job_items_once(
        cleanup_config(retention_days=30),
        session_scope_factory=cleanup_db.session_scope,
        lock_enabled=False,
    )

    assert result.status == "noop"
    assert result.cleaned_job_count == 0
    assert result.deleted_item_count == 0
    assert cleanup_db.item_count_for_job(recent_terminal_job) == 3
    assert cleanup_db.item_count_for_job(active_job) == 2


def test_import_job_item_cleanup_batches_by_whole_job_and_is_idempotent(
    cleanup_db: CleanupTestDb,
) -> None:
    first_job = cleanup_db.create_job(
        status=ImportJobStatus.CANCELLED,
        item_count=3,
        completed_days_ago=10,
        updated_days_ago=10,
    )
    second_job = cleanup_db.create_job(
        status=ImportJobStatus.VALIDATION_ERROR,
        item_count=3,
        completed_days_ago=9,
        updated_days_ago=9,
    )
    config = cleanup_config(retention_days=7, job_batch_limit=1)

    first_result = cleanup_import_job_items_once(
        config,
        session_scope_factory=cleanup_db.session_scope,
        lock_enabled=False,
    )

    assert first_result.status == "success"
    assert first_result.candidate_job_count == 2
    assert first_result.cleaned_job_count == 1
    assert first_result.deleted_item_count == 3
    assert cleanup_db.item_count_for_job(first_job) == 0
    assert cleanup_db.item_count_for_job(second_job) == 3

    second_result = cleanup_import_job_items_once(
        config,
        session_scope_factory=cleanup_db.session_scope,
        lock_enabled=False,
    )
    assert second_result.status == "success"
    assert second_result.candidate_job_count == 1
    assert second_result.cleaned_job_count == 1
    assert second_result.deleted_item_count == 3
    assert cleanup_db.item_count_for_job(second_job) == 0

    third_result = cleanup_import_job_items_once(
        config,
        session_scope_factory=cleanup_db.session_scope,
        lock_enabled=False,
    )
    assert third_result.status == "noop"
    assert third_result.deleted_item_count == 0


def test_import_job_item_cleanup_can_be_disabled() -> None:
    result = cleanup_import_job_items_once(
        cleanup_config(enabled=False),
        lock_enabled=False,
    )

    assert result.status == "skipped"
    assert result.skipped_reason == "disabled"


def test_import_job_item_cleanup_loop_survives_normal_exception() -> None:
    async def run_case() -> None:
        calls: list[str] = []
        sleep_count = 0

        async def fake_sleep(_seconds: int) -> None:
            nonlocal sleep_count
            sleep_count += 1
            if sleep_count > 2:
                raise asyncio.CancelledError()

        async def fake_to_thread(func):
            return func()

        def fake_cleanup() -> ImportJobItemCleanupResult:
            calls.append("cleanup")
            if len(calls) == 1:
                raise RuntimeError("temporary db failure")
            return ImportJobItemCleanupResult(
                cleanup_run_id="cleanup-test",
                owner_instance="test",
                status="noop",
                skipped_reason="no_candidate_jobs",
                lock_enabled=False,
                lock_acquired=False,
                lock_strategy="disabled",
                scan_interval="1H",
                finished_item_retention="7D",
                job_batch_limit=50,
                candidate_job_count=0,
                cleaned_job_count=0,
                deleted_item_count=0,
            )

        with pytest.raises(asyncio.CancelledError):
            await run_import_job_item_cleanup_loop(
                cleanup_func=fake_cleanup,
                sleep_func=fake_sleep,
                to_thread_func=fake_to_thread,
            )

        assert calls == ["cleanup", "cleanup"]

    asyncio.run(run_case())


def test_stop_import_job_item_cleanup_task_awaits_cancellation() -> None:
    async def run_case() -> None:
        stopped = asyncio.Event()

        async def wait_forever() -> None:
            try:
                await asyncio.sleep(3600)
            finally:
                stopped.set()

        task = asyncio.create_task(wait_forever())
        await asyncio.sleep(0)
        await stop_import_job_item_cleanup_task(task)

        assert task.done()
        assert stopped.is_set()

    asyncio.run(run_case())
