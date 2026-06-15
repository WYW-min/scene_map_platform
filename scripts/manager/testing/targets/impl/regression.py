from __future__ import annotations

from manager.common.constants import TestTarget
from manager.testing.progress import ProgressReporter
from manager.testing.regression import (
    load_regression_plan,
    regression_case_name,
    regression_command_steps,
)
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy
from manager.testing.summary import TestCategoryResult


class RegressionTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.REGRESSION.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        regression_path = request.suite or request.selector
        if not regression_path:
            raise SystemExit("Usage: just test regression config/test-regression/<file>.yml")
        plan = load_regression_plan(regression_path)
        ctx.run_log.append(
            f"[scene-map] 开始运行回测计划：name={plan.name}, mode={plan.mode}, "
            f"source={plan.source or '-'}\n"
        )
        results: list[TestCategoryResult] = []
        progress = ProgressReporter(total=len(plan.cases), desc="回测进度")
        try:
            for case in plan.cases:
                steps = []
                for command in case.commands:
                    steps.extend(regression_command_steps(command, plan.mode))
                results.append(ctx.run_steps(regression_case_name(case), steps, progress))
        finally:
            progress.close()
        ctx.write_summary(results)
