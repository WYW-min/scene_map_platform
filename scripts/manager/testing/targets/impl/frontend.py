from __future__ import annotations

from manager.common.constants import TestTarget
from manager.testing.paths import ROOT
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


class FrontendTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.FRONTEND.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        args = ["npm", "run", "test"]
        filters: list[str] = []
        if request.suite and request.target != TestTarget.ALL.value:
            filters.append(f"tests/{request.suite}")
        if request.selector:
            filters.append(request.selector)
        if filters or request.passthrough_args:
            args.append("--")
            args.extend(filters)
            args.extend(request.passthrough_args)
        ctx.run_single_category("前端测试", [(args, ROOT / "frontend", None)])
