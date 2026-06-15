from __future__ import annotations

from manager.common.constants import RunMode
from manager.run.executors.impl import DockerComposeExecutionAdapter
from manager.run.plans.base import RunBinding, RunPlan, RunPlanner, RunPlanRequest
from manager.run.targets.impl import BackendComposeTarget, FrontendComposeTarget, GatewayComposeTarget


class DockerRunPlanner(RunPlanner):
    kind = RunMode.DOCKER

    def build(self, request: RunPlanRequest) -> RunPlan:
        compose_executor = DockerComposeExecutionAdapter(root=request.root, cfg=request.cfg)
        return RunPlan(
            kind=self.kind.value,
            bindings=(
                RunBinding(
                    BackendComposeTarget(cfg=request.cfg, root=request.root),
                    compose_executor,
                ),
                RunBinding(
                    FrontendComposeTarget(cfg=request.cfg, root=request.root),
                    compose_executor,
                ),
                RunBinding(
                    GatewayComposeTarget(cfg=request.cfg, root=request.root),
                    compose_executor,
                ),
            ),
        )
