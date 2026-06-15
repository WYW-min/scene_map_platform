from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manager.config import RenderedEnvPaths
from manager.run.plans import RunPlan


@dataclass
class RunWorkflowContext:
    action: str
    kind: str | None = None
    generate: bool = True
    config_path: str | Path | None = None
    resolved_config_path: Path | None = None
    current_cfg: dict[str, Any] | None = None
    current_kind: str | None = None
    cfg: dict[str, Any] | None = None
    env_paths: RenderedEnvPaths | None = None
    plan: RunPlan | None = None
    run_id: str | None = None
    stopped_current_run: bool = False


RunStage = Callable[[RunWorkflowContext], RunWorkflowContext]


def run_workflow(ctx: RunWorkflowContext, stages: list[RunStage]) -> RunWorkflowContext:
    for stage in stages:
        ctx = stage(ctx)
    return ctx
