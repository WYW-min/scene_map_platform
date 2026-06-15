from __future__ import annotations

import os

from manager import config
from manager.common.constants import RunMode, TestTarget
from manager.testing.managed_app import (
    ManagedTestApp,
    external_base_url,
    external_test_config_notice,
    playwright_env,
)
from manager.testing.modes import test_all_mode
from manager.testing.paths import ROOT
from manager.testing.progress import ProgressReporter
from manager.testing.steps import (
    external_connectivity_steps,
    lint_steps,
    manager_test_steps,
    playwright_test_args,
)
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy
from manager.testing.summary import TestCategoryResult


class AllTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.ALL.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        mode = test_all_mode(request.suite, request.selector)
        ctx.run_log.append(f"[scene-map] 开始运行全部测试：mode={mode}\n")
        results: list[TestCategoryResult] = []
        progress = ProgressReporter(total=7)
        try:
            results.append(ctx.run_steps("Lint 检查", lint_steps(TestTarget.ALL.value), progress))
            if results[-1].status != "passed":
                ctx.write_summary(results)
                return
            results.append(ctx.run_steps("Manager 自测", manager_test_steps(), progress))
            if results[-1].status != "passed":
                ctx.write_summary(results)
                return
            managed_app: ManagedTestApp | None = None
            base_url = external_base_url(mode)
            if not os.environ.get("PW_BASE_URL"):
                managed_app = ManagedTestApp.start(mode, ctx.run_log)
                base_url = managed_app.base_url
            try:
                results.append(
                    ctx.run_steps(
                        "外部连通性测试",
                        external_connectivity_steps(mode, base_url),
                        progress,
                    )
                )
                results.append(
                    ctx.run_steps(
                        "后端测试",
                        [
                            (
                                ["uv", "run", "pytest", "-v", "--ignore=tests/external"],
                                ROOT / "backend",
                                config.merged_env(mode),
                            )
                        ],
                        progress,
                    )
                )
            finally:
                if managed_app is not None:
                    managed_app.stop()
            results.append(
                ctx.run_steps(
                    "前端测试",
                    [
                        (["npm", "run", "typecheck"], ROOT / "frontend", None),
                        (["npm", "run", "test"], ROOT / "frontend", None),
                    ],
                    progress,
                )
            )
            ctx.run_log.append(external_test_config_notice(mode, "Smoke"))
            results.append(
                ctx.run_steps(
                    "Smoke 测试",
                    [
                        (
                            playwright_test_args(TestTarget.SMOKE.value),
                            ROOT / "frontend",
                            playwright_env(mode),
                        )
                    ],
                    progress,
                )
            )
            ctx.run_log.append(external_test_config_notice(mode, "E2E"))
            results.append(
                ctx.run_steps(
                    "E2E 测试",
                    [
                        (
                            playwright_test_args(TestTarget.E2E.value),
                            ROOT / "frontend",
                            playwright_env(mode),
                        )
                    ],
                    progress,
                )
            )
            config.render_env(mode, run_kind=RunMode.LOCAL.value)
            ctx.write_summary(results)
        finally:
            progress.close()
