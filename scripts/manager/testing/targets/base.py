from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Protocol

from manager.logs.test import TestRunLogger
from manager.testing.progress import ProgressReporter
from manager.testing.summary import TestCategoryResult
from manager.testing.types import TestStep


@dataclass(frozen=True)
class TestRunRequest:
    target: str
    suite: str
    selector: str
    passthrough_args: list[str]


class TestRunContext(Protocol):
    run_log: TestRunLogger

    def run_steps(
        self,
        name: str,
        steps: list[TestStep],
        progress: ProgressReporter | None = None,
    ) -> TestCategoryResult:
        ...

    def run_single_category(self, name: str, steps: list[TestStep]) -> None:
        ...

    def write_summary(self, results: list[TestCategoryResult]) -> None:
        ...


class TestTargetStrategy(ABC):
    target_names: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        raise NotImplementedError
