from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from manager.common.constants import RunMode
from manager.run.executors import ExecutionAdapter
from manager.run.targets import RunTarget


@dataclass(frozen=True)
class RunBinding:
    target: RunTarget
    executor: ExecutionAdapter


@dataclass(frozen=True)
class RunPlan:
    kind: str
    bindings: tuple[RunBinding, ...]


@dataclass(frozen=True)
class RunPlanRequest:
    cfg: dict
    root: Path
    runtime_dir: Path
    log_dir: Path
    run_id: str
    generate: bool
    config_path: Path


class RunPlanner(ABC):
    kind: ClassVar[RunMode]

    @abstractmethod
    def build(self, request: RunPlanRequest) -> RunPlan:
        raise NotImplementedError
