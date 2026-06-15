from __future__ import annotations

from pathlib import Path

from manager.common import info, run
from manager.common.constants import (
    LOG_TARGETS,
    PROCESS_TARGETS,
    LogScope,
    RunMode,
    SERVICE_BACKEND,
    SERVICE_FRONTEND,
    SERVICE_GATEWAY,
)
from manager.logs import paths as log_paths
from manager.logs.reader import tail_file
import manager.run.state as state
import manager.run.status_view as status_view
from manager.run.runtime.process import process_status


def run_logs(
    scope: str = LogScope.SERVER.value,
    *,
    target: str = "view",
    lines: int = 200,
    follow: bool = True,
) -> None:
    if scope in LOG_TARGETS and target == "view":
        target = scope
        scope = LogScope.SERVER.value
    scope = (scope or LogScope.SERVER.value).strip().lower()
    target = (target or "view").strip().lower()
    if scope == LogScope.TEST.value:
        tail_test_log(target, lines=lines, follow=follow)
        return
    if scope != LogScope.SERVER.value:
        raise SystemExit(f"Unknown log scope: {scope}. Available: server, test")
    if target == "view":
        status_view.server_view_lines(emit=False)
        tail_file(log_paths.current_view_path(LogScope.SERVER.value), lines=lines, follow=follow)
        return
    target = normalize_log_target(target)
    if lines <= 0:
        raise SystemExit("--lines must be greater than 0")
    kind = state.current_run_kind()
    cfg = state.cfg_with_generated_local_overrides(state.load_existing_run_config())
    info(
        f"showing logs: run_kind={kind}, target={target}, "
        f"lines={lines}, follow={'yes' if follow else 'no'}"
    )
    if kind == RunMode.DOCKER.value:
        docker_single_container_logs(cfg, target, lines, follow)
        return
    if target == SERVICE_GATEWAY:
        docker_single_container_logs(cfg, target, lines, follow)
        return
    ensure_local_log_available(cfg, target)
    tail_local_logs(local_log_paths(cfg, target), lines, follow)


def normalize_log_target(target: str) -> str:
    value = (target or SERVICE_BACKEND).strip().lower()
    if value not in LOG_TARGETS:
        raise SystemExit(f"Unknown log target: {target}. Available: backend, frontend, gateway")
    return value


def local_log_paths(cfg: dict, target: str) -> list[Path]:
    if target in PROCESS_TARGETS:
        return [local_log_path(cfg, target)]
    return []


def local_log_path(cfg: dict, target: str) -> Path:
    alias = state.log_dir() / f"{target}.log"
    if alias.exists() or alias.is_symlink():
        return alias
    current = process_status(
        target,
        state.runtime_dir(),
        state.log_dir(),
        state.hot_reload_port(cfg, target),
    )
    return current.log_path


def ensure_local_log_available(cfg: dict, target: str) -> None:
    if target not in PROCESS_TARGETS:
        return
    port = state.hot_reload_port(cfg, target)
    current = process_status(target, state.runtime_dir(), state.log_dir(), port)
    if current.state == "unmanaged-listening":
        raise SystemExit(status_view.unmanaged_process_message(target, current.port))


def tail_local_logs(paths: list[Path], lines: int, follow: bool) -> None:
    if not paths:
        return
    for path in paths:
        info(f"log file: {state.display_path(path)}")
    cmd = ["tail", "-n", str(lines)]
    if follow:
        cmd.append("-F")
    cmd.extend(str(path) for path in paths)
    run_log_command(cmd)


def docker_single_container_logs(cfg: dict, target: str, lines: int, follow: bool) -> None:
    if target == SERVICE_BACKEND:
        container_name = state.backend_container_name(cfg)
    elif target == SERVICE_FRONTEND:
        container_name = state.frontend_container_name(cfg)
    else:
        container_name = state.gateway_container_name(cfg)
    info(f"container log: {container_name}")
    cmd = ["docker", "logs", "--tail", str(lines)]
    if follow:
        cmd.append("-f")
    cmd.append(container_name)
    run_log_command(cmd)


def tail_test_log(target: str, *, lines: int, follow: bool) -> None:
    if target == "view":
        tail_file(log_paths.current_view_path(LogScope.TEST.value), lines=lines, follow=follow)
        return
    latest = log_paths.latest_run_dir(LogScope.TEST.value)
    if latest is None:
        raise SystemExit("没有可用的测试日志")
    if target in {"test", "details", "detail"}:
        path = latest / "test.log"
    else:
        path = latest / f"{target}.log"
    tail_file(path, lines=lines, follow=follow)


def run_log_command(cmd: list[str]) -> None:
    try:
        run(cmd, cwd=state.ROOT, check=False)
    except KeyboardInterrupt:
        print("", flush=True)
