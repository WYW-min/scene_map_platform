from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class RunTargetSpec:
    service: str
    cwd: Path
    env_target: str
    log_target: str
    command: list[str] = field(default_factory=list)
    port: int | None = None
    env: dict[str, str] = field(default_factory=dict)
    compose_service: str = ""
    container_name: str = ""
    internal_port: int | None = None


class RunTarget(Protocol):
    service: str

    def build_spec(self) -> RunTargetSpec:
        ...
