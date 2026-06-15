from __future__ import annotations

from manager import config
from manager.common import info, is_port_open
from manager.common.constants import (
    PROCESS_TARGETS,
    RunMode,
    SERVICE_BACKEND,
    SERVICE_FRONTEND,
    SERVICE_NGINX,
    SERVICE_TARGETS,
)
from manager.logs.server import ServerViewLogger
import manager.run.state as state
from manager.run.runtime.process import ProcessStatus, process_status


def unmanaged_process_message(target: str, port: int) -> str:
    return (
        f"{target} 端口 {port} 已被非 manager 托管进程占用，无法接管该进程日志。"
        "请先停止占用该端口的进程，再执行 `just start local` 让 manager 重新托管。"
    )


def docker_status_line(cfg: dict, target: str, *, emit: bool = True) -> str:
    local = config.local_config(cfg)
    if target == SERVICE_BACKEND:
        container_name = state.backend_container_name(cfg)
        port = config.BACKEND_CONTAINER_PORT
        container_state = state.docker_container_state_for(container_name)
        line = f"backend: {container_state}, container={container_name}, internal_port={port}"
        if emit:
            info(line)
        return line
    if target == SERVICE_FRONTEND:
        container_name = state.frontend_container_name(cfg)
        port = config.FRONTEND_CONTAINER_PORT
        container_state = state.docker_container_state_for(container_name)
        line = f"frontend: {container_state}, container={container_name}, internal_port={port}"
        if emit:
            info(line)
        return line
    if target == SERVICE_NGINX:
        return _gateway_status_line(local, cfg, emit=emit)
    raise SystemExit(f"Unknown docker status target: {target}")


def local_status_line(cfg: dict, target: str, *, emit: bool = True) -> str:
    local = config.local_config(cfg)
    if target in PROCESS_TARGETS:
        port = state.hot_reload_port(cfg, target)
        current = process_status(target, state.runtime_dir(), state.log_dir(), port)
        if current.state == "unmanaged-listening":
            line = (
                f"{target}: unmanaged-listening, port={current.port}, log=unavailable, "
                "reason=端口已被非 manager 托管进程占用，无法接管日志"
            )
            if emit:
                info(line)
            return line
        pid_text = f", pid={current.pid}" if current.pid is not None else ""
        run_text = f", run_id={current.run_id}" if current.run_id else ""
        line = (
            f"{target}: {current.state}{pid_text}{run_text}, port={current.port}, "
            f"log={current.log_path.relative_to(state.ROOT)}"
        )
        if emit:
            info(line)
        return line
    if target == SERVICE_NGINX:
        return _gateway_status_line(local, cfg, emit=emit)
    raise SystemExit(f"Unknown local status target: {target}")


def log_process_start_result(target: str, current: ProcessStatus) -> None:
    if current.state == "running":
        info(
            f"{target} running: pid={current.pid}, run_id={current.run_id}, port={current.port}, "
            f"log={current.log_path.relative_to(state.ROOT)}"
        )
    elif current.state == "unmanaged-listening":
        info(f"{target} 未启动：{unmanaged_process_message(target, current.port)}")
    else:
        info(
            f"{target} did not reach running state; check "
            f"{current.log_path.relative_to(state.ROOT)}"
        )


def server_view_lines(*, emit: bool = False) -> list[str]:
    kind = state.current_run_kind()
    cfg = state.cfg_with_generated_local_overrides(state.load_existing_run_config())
    state.log_dir().mkdir(parents=True, exist_ok=True)
    lines = [
        f"mode={config.CONFIG_MODE}, run_kind={kind}, target=all",
        f"run_config_path={state.display_path(config.active_config_path())}",
        f"generated_config_path={state.display_path(config.generated_config_path())}",
        f"public_base_url={config.public_base_url(cfg)}",
    ]
    if emit:
        for line in lines:
            info(line)
    for item in SERVICE_TARGETS:
        if kind == RunMode.DOCKER.value:
            lines.append(docker_status_line(cfg, item, emit=emit))
        else:
            lines.append(local_status_line(cfg, item, emit=emit))
    runtime = config.read_runtime()
    run_id = runtime.get("run_id") if isinstance(runtime.get("run_id"), str) else None
    ServerViewLogger().write(lines, run_id=run_id)
    return lines


def _gateway_status_line(local: dict, cfg: dict, *, emit: bool) -> str:
    port = int(local["gateway"]["port"])
    container_name = state.gateway_container_name(cfg)
    running = state.docker_container_running_for(container_name)
    detail = ""
    if running:
        gateway_state = "running"
        published_ports = state.docker_container_host_ports_for(container_name)
        env_port = state.docker_container_env_for(container_name).get("GATEWAY_PORT")
        mismatches: list[str] = []
        if env_port != str(port):
            mismatches.append(f"env GATEWAY_PORT={env_port or '-'}")
        if port not in published_ports:
            ports_text = ",".join(str(item) for item in sorted(published_ports)) or "-"
            mismatches.append(f"published={ports_text}")
        if mismatches:
            gateway_state = "running(config-mismatch)"
            detail = f", {'; '.join(mismatches)}"
    elif is_port_open(port):
        gateway_state = "unmanaged-listening"
    else:
        gateway_state = "stopped"
    line = f"nginx: {gateway_state}, container={container_name}, port={port}{detail}"
    if emit:
        info(line)
    return line
