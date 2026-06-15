from __future__ import annotations

import os

from manager import config
from manager.common.constants import RunMode, TestTarget
from manager.testing.managed_app import ManagedTestApp, external_base_url
from manager.testing.modes import test_all_mode
from manager.testing.progress import ProgressReporter
from manager.testing.steps import external_connectivity_steps
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


class ConnectivityTestStrategy(TestTargetStrategy):
    target_names = (
        TestTarget.CONNECTIVITY.value,
        "external-connectivity",
        "external_connectivity",
    )

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        mode = test_all_mode(request.suite, request.selector)
        ctx.run_log.append(f"[scene-map] 开始运行外部连通性测试：mode={mode}\n")
        progress = ProgressReporter(total=1)
        managed_app: ManagedTestApp | None = None
        base_url = external_base_url(mode)
        try:
            if not os.environ.get("PW_BASE_URL"):
                managed_app = ManagedTestApp.start(mode, ctx.run_log)
                base_url = managed_app.base_url
            result = ctx.run_steps(
                "外部连通性测试",
                external_connectivity_steps(mode, base_url),
                progress,
            )
        finally:
            if managed_app is not None:
                managed_app.stop()
            config.render_env(mode, run_kind=RunMode.LOCAL.value)
            progress.close()
        ctx.write_summary([result])
