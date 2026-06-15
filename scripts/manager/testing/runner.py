from __future__ import annotations

from manager.logs.test import TestRunLogger
from manager.testing.executor import TestStepExecutor
from manager.testing.execution import run_test_steps
from manager.testing.modes import normalize_test_passthrough
from manager.testing.progress import ProgressReporter
from manager.testing.summary import (
    TestCategoryResult,
    print_test_summary,
)
from manager.testing.targets import TestRunRequest, resolve_test_strategy
from manager.testing.types import TestStep


class TestRunner:
    def __init__(
        self,
        *,
        run_log: TestRunLogger | None = None,
        executor: TestStepExecutor | None = None,
    ) -> None:
        self.run_log = run_log or TestRunLogger.start()
        self.executor = executor or TestStepExecutor()

    def run(
        self,
        target: str,
        suite: str,
        selector: str,
        extra_args: list[str] | None = None,
    ) -> None:
        selector, passthrough_args = normalize_test_passthrough(selector, extra_args)
        request = TestRunRequest(
            target=target,
            suite=suite,
            selector=selector,
            passthrough_args=passthrough_args,
        )
        resolve_test_strategy(target).run(request, self)

    def run_single_category(
        self,
        name: str,
        steps: list[TestStep],
    ) -> None:
        progress = ProgressReporter(total=1)
        try:
            result = self.run_steps(name, steps, progress)
        finally:
            progress.close()
        self.write_summary([result])

    def run_steps(
        self,
        name: str,
        steps: list[TestStep],
        progress: ProgressReporter | None = None,
    ) -> TestCategoryResult:
        return run_test_steps(
            name,
            steps,
            self.run_log,
            progress,
            executor=self.executor,
        )

    def write_summary(self, results: list[TestCategoryResult]) -> None:
        self.run_log.write_summary(results)
        print_test_summary(results)


def test(target: str, suite: str, selector: str, extra_args: list[str] | None = None) -> None:
    TestRunner().run(target, suite, selector, extra_args)
