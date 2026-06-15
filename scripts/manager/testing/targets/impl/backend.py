from __future__ import annotations

from manager import config
from manager.common.constants import TestTarget
from manager.testing.modes import backend_mode_and_args
from manager.testing.paths import ROOT
from manager.testing.steps import backend_test_args, with_local_auth_test_accounts
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


class BackendTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.BACKEND.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        mode, backend_suite, backend_selector, backend_passthrough = backend_mode_and_args(
            request.suite,
            request.selector,
            request.passthrough_args,
        )
        args = backend_test_args(
            backend_suite,
            backend_selector,
            request.target,
            backend_passthrough,
        )
        env = config.merged_env(mode)
        ctx.run_log.append(f"[scene-map] running backend tests: mode={mode}\n")
        if backend_suite == "external" and request.target != TestTarget.ALL.value:
            env["SCENE_MAP_RUN_EXTERNAL_TESTS"] = "1"
            env = with_local_auth_test_accounts(mode, env)
        ctx.run_single_category("后端测试", [(args, ROOT / "backend", env)])
