from __future__ import annotations

from manager.common.constants import TestTarget
from manager.testing.steps import manager_test_steps
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


class ManagerTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.MANAGER.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        if request.suite or request.selector or request.passthrough_args:
            raise SystemExit("Usage: just test manager")
        ctx.run_log.append("[scene-map] running manager self tests\n")
        ctx.run_single_category("Manager 自测", manager_test_steps())
