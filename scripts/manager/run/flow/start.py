from __future__ import annotations

from pathlib import Path

import manager.run.status_view as status_view
from manager.run.context import RunWorkflowContext, run_workflow
from manager.run.flow import start_stages
from manager.run.flow.stop import StopWorkflow


class StartWorkflow:
    def run(
        self,
        kind: str | None = None,
        *,
        generate: bool = True,
        config_path: str | Path | None = None,
    ) -> None:
        run_workflow(
            RunWorkflowContext(
                action="start",
                kind=kind,
                generate=generate,
                config_path=config_path,
            ),
            [
                start_stages.resolve_start_request,
                start_stages.discover_start_state,
                lambda ctx: start_stages.reconcile_start_state(
                    ctx,
                    stop_current=lambda path: StopWorkflow().run(fallback_config_path=path),
                ),
                start_stages.prepare_start_artifacts,
                start_stages.build_start_plan,
                start_stages.execute_start_plan,
            ],
        )
        status_view.server_view_lines(emit=True)
