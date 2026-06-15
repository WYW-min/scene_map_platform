from __future__ import annotations

from manager.common.constants import TestTarget
from manager.testing.steps import lint_steps, lint_target
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


class LintTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.LINT.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        target = lint_target(request.suite, request.selector, request.passthrough_args)
        ctx.run_log.append(f"[scene-map] running lint: target={target}\n")
        ctx.run_single_category("Lint 检查", lint_steps(target))
