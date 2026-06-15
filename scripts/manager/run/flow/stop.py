from __future__ import annotations

from pathlib import Path

from manager import config
from manager.common import info
import manager.run.state as state
from manager.run.runtime.process import ProcessStatus
from manager.run.plans import build_run_plan, stop_plan


class StopWorkflow:
    def run(self, *, fallback_config_path: str | Path | None = None) -> None:
        kind = state.current_run_kind(fallback_config_path=fallback_config_path)
        cfg = state.cfg_with_generated_local_overrides(
            state.load_existing_run_config(fallback_config_path=fallback_config_path)
        )
        state.log_dir().mkdir(parents=True, exist_ok=True)
        plan = build_run_plan(
            kind=kind,
            cfg=cfg,
            root=state.ROOT,
            runtime_dir=state.runtime_dir(),
            log_dir=state.log_dir(),
            run_id="",
            generate=False,
            config_path=config.active_config_path(),
        )
        for spec, result in stop_plan(plan):
            if isinstance(result, ProcessStatus):
                run_text = f", run_id={result.run_id}" if result.run_id else ""
                info(
                    f"{spec.service}: {result.state}{run_text}, port={result.port}, "
                    f"log={result.log_path.relative_to(state.ROOT)}"
                )
