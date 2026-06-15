from __future__ import annotations

from manager.common.constants import RunMode
from manager.run.executors.impl import DockerComposeExecutionAdapter, ProcessExecutionAdapter
from manager.run.plans.base import RunBinding, RunPlan, RunPlanner, RunPlanRequest
from manager.run.targets.impl import BackendProcessTarget, FrontendProcessTarget, GatewayComposeTarget


class LocalRunPlanner(RunPlanner):
    kind = RunMode.LOCAL

    def build(self, request: RunPlanRequest) -> RunPlan:
        process_executor = ProcessExecutionAdapter(
            runtime_dir=request.runtime_dir,
            log_dir=request.log_dir,
            run_id=request.run_id,
        )
        compose_executor = DockerComposeExecutionAdapter(root=request.root, cfg=request.cfg)
        return RunPlan(
            kind=self.kind.value,
            bindings=(
                RunBinding(
                    BackendProcessTarget(
                        cfg=request.cfg,
                        root=request.root,
                        generate=request.generate,
                        config_path=request.config_path,
                    ),
                    process_executor,
                ),
                RunBinding(
                    FrontendProcessTarget(
                        cfg=request.cfg,
                        root=request.root,
                        generate=request.generate,
                        config_path=request.config_path,
                    ),
                    process_executor,
                ),
                RunBinding(
                    GatewayComposeTarget(cfg=request.cfg, root=request.root),
                    compose_executor,
                ),
            ),
        )
