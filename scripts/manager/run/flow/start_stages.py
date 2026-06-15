from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from manager import config
from manager.common import info
from manager.common.constants import RUN_MODES, RunMode
import manager.run.state as state
import manager.run.status_view as status_view
from manager.run.context import RunWorkflowContext
from manager.run.runtime.process import ProcessStatus
from manager.run.plans import build_run_plan, start_plan


def resolve_start_request(ctx: RunWorkflowContext) -> RunWorkflowContext:
    resolved_config_path = state.resolve_start_config_path(
        generate=ctx.generate,
        config_path=ctx.config_path,
    )
    kind = ctx.kind
    if kind is None:
        kind = config.default_run_kind(
            config.load_config(config.CONFIG_MODE, config_path=resolved_config_path)
        )
    if kind not in RUN_MODES:
        raise SystemExit(f"Unknown start mode: {kind}. Available: {', '.join(RUN_MODES)}")
    if not ctx.generate:
        state.ensure_generated_config(kind)
    if kind == RunMode.LOCAL.value:
        state.ensure_local_dependencies()
    ctx.kind = kind
    ctx.resolved_config_path = resolved_config_path
    return ctx


def discover_start_state(ctx: RunWorkflowContext) -> RunWorkflowContext:
    if ctx.resolved_config_path is None:
        raise RuntimeError("start workflow missing resolved_config_path")
    ctx.current_cfg = state.cfg_with_generated_local_overrides(
        state.load_existing_run_config(fallback_config_path=ctx.resolved_config_path)
    )
    ctx.current_kind = state.current_run_kind(fallback_config_path=ctx.resolved_config_path)
    return ctx


def reconcile_start_state(
    ctx: RunWorkflowContext,
    *,
    stop_current: Callable[[Path], None],
) -> RunWorkflowContext:
    if ctx.resolved_config_path is None or ctx.current_cfg is None:
        raise RuntimeError("start workflow missing current run state")
    active_config_path = config.active_config_path()
    if ctx.resolved_config_path != active_config_path and state.app_running_for_config(
        ctx.current_cfg
    ):
        info(
            f"switching config: {state.display_path(active_config_path)} -> "
            f"{state.display_path(ctx.resolved_config_path)}"
        )
        stop_current(ctx.resolved_config_path)
        ctx.stopped_current_run = True
    if ctx.current_kind != ctx.kind and not ctx.stopped_current_run:
        info(f"switching run kind: {ctx.current_kind} -> {ctx.kind}")
        stop_current(ctx.resolved_config_path)
    return ctx


def prepare_start_artifacts(ctx: RunWorkflowContext) -> RunWorkflowContext:
    if ctx.kind is None or ctx.resolved_config_path is None:
        raise RuntimeError("start workflow missing resolved request")
    if ctx.generate:
        ctx.env_paths = config.render_env(
            config.CONFIG_MODE,
            run_kind=ctx.kind,
            config_path=ctx.resolved_config_path,
        )
        ctx.cfg = config.load_config(config.CONFIG_MODE, config_path=ctx.resolved_config_path)
    else:
        ctx.env_paths = config.RenderedEnvPaths(
            backend=config.backend_env_path(),
            backend_config=config.generated_backend_config_path(),
            frontend=config.frontend_env_path(),
            docker=config.docker_env_path(),
            runtime=config.runtime_path(),
        )
        ctx.cfg = state.cfg_with_generated_local_overrides(
            config.load_config(config.CONFIG_MODE, config_path=ctx.resolved_config_path)
        )
    ctx.run_id = state.new_run_id()
    state.log_dir().mkdir(parents=True, exist_ok=True)
    action = "Generated env" if ctx.generate else "Using existing generated env"
    info(
        f"{action}: "
        f"backend={ctx.env_paths.backend.relative_to(state.ROOT)}, "
        f"frontend={ctx.env_paths.frontend.relative_to(state.ROOT)}, "
        f"docker={ctx.env_paths.docker.relative_to(state.ROOT)}, "
        f"runtime={ctx.env_paths.runtime.relative_to(state.ROOT)}"
    )
    return ctx


def build_start_plan(ctx: RunWorkflowContext) -> RunWorkflowContext:
    if (
        ctx.kind is None
        or ctx.resolved_config_path is None
        or ctx.cfg is None
        or ctx.run_id is None
    ):
        raise RuntimeError("start workflow missing plan inputs")
    ctx.plan = build_run_plan(
        kind=ctx.kind,
        cfg=ctx.cfg,
        root=state.ROOT,
        runtime_dir=state.runtime_dir(),
        log_dir=state.log_dir(),
        run_id=ctx.run_id,
        generate=ctx.generate,
        config_path=ctx.resolved_config_path,
    )
    return ctx


def execute_start_plan(ctx: RunWorkflowContext) -> RunWorkflowContext:
    if (
        ctx.kind is None
        or ctx.resolved_config_path is None
        or ctx.cfg is None
        or ctx.run_id is None
        or ctx.plan is None
    ):
        raise RuntimeError("start workflow missing execution inputs")
    if ctx.kind == RunMode.DOCKER.value:
        state.record_run(ctx.kind, ctx.run_id, ctx.resolved_config_path)
        info(f"Generated run_id: {ctx.run_id}")
    else:
        state.record_run(ctx.kind, config_path=ctx.resolved_config_path)
        info(f"Prepared run_id for newly started local processes: {ctx.run_id}")
    for spec, result in start_plan(ctx.plan):
        if isinstance(result, ProcessStatus):
            status_view.log_process_start_result(spec.service, result)
    return ctx
