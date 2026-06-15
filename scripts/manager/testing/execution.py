from __future__ import annotations

from time import monotonic

from manager.logs.test import TestRunLogger
from manager.testing.executor import TestStepExecutor
from manager.testing.progress import ProgressReporter
from manager.testing.summary import (
    TestCategoryResult,
    TestItemCounts,
    parse_test_item_counts,
)
from manager.testing.types import TestStep


def run_test_steps(
    name: str,
    steps: list[TestStep],
    run_log: TestRunLogger,
    progress: ProgressReporter | None = None,
    executor: TestStepExecutor | None = None,
) -> TestCategoryResult:
    executor = executor or TestStepExecutor()
    run_log.section_start(name)
    started_at = monotonic()
    exit_code = 0
    passed_items = 0
    total_items = 0
    skipped_items = 0
    failed_items = 0
    sub_progress = ProgressReporter(
        total=max(len(steps), 1),
        desc=f"{name}步骤",
        unit="步",
        position=1,
        leave=False,
    )
    try:
        for cmd, cwd, env in steps:
            result = executor.run(
                cmd,
                cwd,
                env,
                run_log=run_log,
                progress=sub_progress,
                category_name=name,
            )
            if result.exit_code != 0 and exit_code == 0:
                exit_code = result.exit_code
            counts = parse_test_item_counts(cmd, result.output)
            if counts is None:
                counts = TestItemCounts(
                    passed=1 if result.exit_code == 0 else 0,
                    total=1,
                    failed=0 if result.exit_code == 0 else 1,
                )
            passed_items += counts.passed
            total_items += counts.total
            skipped_items += counts.skipped
            failed_items += counts.failed
    finally:
        sub_progress.close()
    duration = monotonic() - started_at
    status = "passed" if exit_code == 0 else "failed"
    result = TestCategoryResult(
        name=name,
        status=status,
        duration_seconds=duration,
        exit_code=exit_code,
        passed_items=passed_items,
        total_items=total_items,
        skipped_items=skipped_items,
        failed_items=failed_items,
    )
    run_log.section_end(result)
    if progress is not None:
        progress.update(f"{name} {'PASS' if status == 'passed' else 'FAIL'}")
    return result
