from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import ClassVar

from manager.common.constants import RuntimeKind
from manager.run.targets import RunTargetSpec


class ExecutionAdapter(ABC):
    kind: ClassVar[RuntimeKind]

    @abstractmethod
    def start(self, spec: RunTargetSpec) -> object:
        ...

    def start_many(self, specs: Sequence[RunTargetSpec]) -> list[tuple[RunTargetSpec, object]]:
        return [(spec, self.start(spec)) for spec in specs]

    @abstractmethod
    def stop(self, spec: RunTargetSpec) -> object:
        ...

    def stop_many(self, specs: Sequence[RunTargetSpec]) -> list[tuple[RunTargetSpec, object]]:
        return [(spec, self.stop(spec)) for spec in reversed(specs)]

    @abstractmethod
    def status(self, spec: RunTargetSpec) -> object:
        ...
