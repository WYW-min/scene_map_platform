from __future__ import annotations

from pathlib import Path

from manager.common.constants import RunMode
import manager.run.state as state
from manager.run.flow.start import StartWorkflow
from manager.run.flow.stop import StopWorkflow


class RestartWorkflow:
    def run(
        self,
        *,
        generate: bool = True,
        config_path: str | Path | None = None,
    ) -> None:
        resolved_config_path = state.resolve_restart_config_path(
            generate=generate,
            config_path=config_path,
        )
        if generate:
            state.load_restart_target_config(resolved_config_path)
        kind = state.current_run_kind(fallback_config_path=resolved_config_path)
        if kind == RunMode.LOCAL.value:
            state.ensure_local_dependencies()
        StopWorkflow().run(fallback_config_path=resolved_config_path)
        StartWorkflow().run(kind, generate=generate, config_path=resolved_config_path)
