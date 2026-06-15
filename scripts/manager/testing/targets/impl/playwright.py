from __future__ import annotations

from manager import config
from manager.common.constants import RunMode, TestTarget
from manager.testing.managed_app import external_test_config_notice, playwright_env
from manager.testing.modes import playwright_mode_and_filters
from manager.testing.paths import ROOT
from manager.testing.steps import playwright_test_args
from manager.testing.targets.base import TestRunContext, TestRunRequest, TestTargetStrategy


def _run_playwright_target(
    request: TestRunRequest,
    ctx: TestRunContext,
    *,
    target: str,
    category_name: str,
    notice_name: str,
) -> None:
    mode, filters, passthrough_args = playwright_mode_and_filters(
        request.suite,
        request.selector,
        request.passthrough_args,
    )
    args = playwright_test_args(target, filters, passthrough_args)
    env = playwright_env(mode)
    ctx.run_log.append(external_test_config_notice(mode, notice_name))
    try:
        ctx.run_single_category(category_name, [(args, ROOT / "frontend", env)])
    finally:
        config.render_env(mode, run_kind=RunMode.LOCAL.value)


class SmokeTestStrategy(TestTargetStrategy):
    target_names = (TestTarget.SMOKE.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        _run_playwright_target(
            request,
            ctx,
            target=TestTarget.SMOKE.value,
            category_name="Smoke 测试",
            notice_name="Smoke",
        )


class E2ETestStrategy(TestTargetStrategy):
    target_names = (TestTarget.E2E.value,)

    def run(self, request: TestRunRequest, ctx: TestRunContext) -> None:
        _run_playwright_target(
            request,
            ctx,
            target=TestTarget.E2E.value,
            category_name="E2E 测试",
            notice_name="E2E",
        )
