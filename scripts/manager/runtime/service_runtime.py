from __future__ import annotations

import json
import subprocess
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from .. import config
from ..command import info, run
from ..docker import compose
from ..processes import (
    ManagedProcess,
    is_port_open,
    process_status,
    start_process,
    stop_process,
)

ROOT = Path(__file__).resolve().parents[3]
GENERATED_DIR = ROOT / ".generated"
LOG_DIR = ROOT / "logs" / "server"

PROCESS_TARGETS = ("backend", "frontend")
SERVICE_TARGETS = ("backend", "frontend", "nginx")
RUN_KINDS = {"local", "docker"}
LOG_TARGETS = {"backend", "frontend", "gateway"}


def _runtime_dir() -> Path:
    return GENERATED_DIR


def _log_dir() -> Path:
    return LOG_DIR


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _run_log_command(cmd: list[str]) -> None:
    try:
        run(cmd, cwd=ROOT, check=False)
    except KeyboardInterrupt:
        print("", flush=True)


def _env_file_values(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key] = value
    return values


def _cfg_with_generated_local_overrides(cfg: dict) -> dict:
    next_cfg = deepcopy(cfg)
    local = config.local_config(next_cfg)
    docker_env = _env_file_values(config.docker_env_path())

    gateway_port = docker_env.get("GATEWAY_PORT")
    if gateway_port:
        local["gateway"]["port"] = int(gateway_port)
    return next_cfg


def _hot_reload_port(cfg: dict, target: str) -> int:
    key = f"{target}_port"
    return int(config.local_config(cfg)["hot_reload"][key])


def _load_config(config_path: str | Path | None = None) -> dict:
    path = config_path if config_path is not None else config.active_config_path()
    return config.load_config(config.CONFIG_MODE, config_path=path)


def _load_existing_run_config(
    *,
    log_missing: bool = True,
    fallback_config_path: str | Path | None = None,
) -> dict:
    try:
        return _load_config()
    except SystemExit as exc:
        active_path = config.active_config_path()
        fallback_path = (
            config.resolve_config_path(fallback_config_path)
            if fallback_config_path is not None
            else config.DEFAULT_CONFIG_PATH
        )
        if active_path == fallback_path:
            raise
        if log_missing:
            info(
                f"active config file is missing: {_display_path(active_path)}; "
                f"falling back to {_display_path(fallback_path)} for service metadata"
            )
        try:
            return config.load_config(config.CONFIG_MODE, config_path=fallback_path)
        except SystemExit:
            raise exc


def _ensure_generated_config(kind: str) -> None:
    required = [
        config.backend_env_path(),
        config.generated_backend_config_path(),
        config.frontend_env_path(),
        config.docker_env_path(),
    ]
    missing = [path for path in required if not path.exists()]
    if missing:
        missing_text = ", ".join(str(path.relative_to(ROOT)) for path in missing)
        raise SystemExit(
            f"--no-generate requires existing generated config files; missing: {missing_text}. "
            "Run `just check-config` first."
        )
    if kind == "docker" and not config.docker_env_path().exists():
        raise SystemExit("--no-generate docker start requires docker/.generated/env")
    if kind == "docker":
        _ensure_docker_generated_upstreams()


def _expected_docker_upstreams() -> dict[str, str]:
    return {
        "BACKEND_UPSTREAM": f"backend:{config.BACKEND_CONTAINER_PORT}",
        "FRONTEND_UPSTREAM": f"frontend:{config.FRONTEND_CONTAINER_PORT}",
    }


def _ensure_docker_generated_upstreams() -> None:
    values = _env_file_values(config.docker_env_path())
    mismatches = [
        f"{key}={values.get(key) or '-'}，期望 {expected}"
        for key, expected in _expected_docker_upstreams().items()
        if values.get(key) != expected
    ]
    if not mismatches:
        return
    details = "；".join(mismatches)
    raise SystemExit(
        "--no-generate docker 不能复用本地热更新模式的 gateway upstream。"
        f"当前 docker/.generated/env 不匹配：{details}。"
        "请执行 `just start docker` 重新生成配置，或先执行 `just check-config` 后不要带 --no-generate 启动 docker。"
    )


def _ensure_local_dependencies() -> None:
    vite_bin = ROOT / "frontend" / "node_modules" / ".bin" / "vite"
    if vite_bin.exists():
        return
    raise SystemExit(
        "frontend dependencies are missing; run `just install frontend` before `just start`."
    )


def _backend_spec(
    cfg: dict,
    *,
    generate: bool,
    config_path: str | Path | None,
) -> ManagedProcess:
    port = _hot_reload_port(cfg, "backend")
    command = [
        "uv",
        "run",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        str(port),
    ]
    command.extend(["--reload", "--reload-dir", "app"])
    return ManagedProcess(
        name="backend",
        command=command,
        cwd=ROOT / "backend",
        port=port,
        env=config.merged_env(
            config.CONFIG_MODE,
            run_kind="local",
            generate=generate,
            config_path=config_path,
        ),
    )


def _frontend_spec(
    cfg: dict,
    *,
    generate: bool,
    config_path: str | Path | None,
) -> ManagedProcess:
    port = _hot_reload_port(cfg, "frontend")
    return ManagedProcess(
        name="frontend",
        command=[
            "npm",
            "run",
            "dev",
            "--",
            "--host",
            "0.0.0.0",
            "--port",
            str(port),
        ],
        cwd=ROOT / "frontend",
        port=port,
        env=config.merged_env(
            config.CONFIG_MODE,
            target="frontend",
            run_kind="local",
            generate=generate,
            config_path=config_path,
        ),
    )


def _spec_for(
    cfg: dict,
    target: str,
    *,
    generate: bool,
    config_path: str | Path | None,
) -> ManagedProcess:
    if target == "backend":
        return _backend_spec(cfg, generate=generate, config_path=config_path)
    if target == "frontend":
        return _frontend_spec(cfg, generate=generate, config_path=config_path)
    raise SystemExit(f"Target is not a managed process: {target}")


def _gateway_container_name(cfg: dict) -> str:
    gateway = config.local_config(cfg).get("gateway", {})
    return str(gateway.get("container_name", "scene-map-platform-gateway-dev"))


def _backend_container_name(cfg: dict) -> str:
    return config.local_container_name(cfg, "backend")


def _frontend_container_name(cfg: dict) -> str:
    return config.local_container_name(cfg, "frontend")


def _gateway_service_name() -> str:
    return "gateway"


def _docker_container_running(container_name: str) -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def _docker_container_inspect(container_name: str) -> dict | None:
    result = subprocess.run(
        ["docker", "inspect", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if not payload:
        return None
    return payload[0]


def _compose_project_name() -> str:
    return "scene-map-platform-dev"


def _docker_container_compose_project(container_name: str) -> str | None:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return None
    labels = inspect.get("Config", {}).get("Labels") or {}
    return labels.get("com.docker.compose.project")


def _docker_container_env(container_name: str) -> dict[str, str]:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return {}
    values: dict[str, str] = {}
    for item in inspect.get("Config", {}).get("Env") or []:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key] = value
    return values


def _docker_container_host_ports(container_name: str) -> set[int]:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return set()
    ports: set[int] = set()
    bindings = inspect.get("HostConfig", {}).get("PortBindings") or {}
    for entries in bindings.values():
        for entry in entries or []:
            host_port = entry.get("HostPort")
            if not host_port:
                continue
            try:
                ports.add(int(host_port))
            except ValueError:
                continue
    return ports


def _stop_container_by_name(container_name: str, label: str) -> None:
    if not _docker_container_running(container_name):
        return
    info(f"{label} still running after compose stop; stopping container by name: {container_name}")
    run(["docker", "stop", container_name], cwd=ROOT, check=False)


def _remove_container_by_name(container_name: str, label: str) -> None:
    if _docker_container_state(container_name) == "missing":
        return
    _stop_container_by_name(container_name, label)
    run(["docker", "rm", container_name], cwd=ROOT, check=False)


def _remove_legacy_compose_container(container_name: str, label: str) -> bool:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return False
    expected_project = _compose_project_name()
    actual_project = _docker_container_compose_project(container_name)
    if actual_project == expected_project:
        return False
    project_text = actual_project or "-"
    info(
        f"{label} found existing container outside current compose project: "
        f"{container_name} (compose_project={project_text}); recreating"
    )
    _remove_container_by_name(container_name, label)
    return True


def _remove_legacy_gateway_names(current_name: str) -> None:
    legacy_names = (
        "scene-map-platform-nginx-dev",
        "scene-map-platform-web-test",
        "scene-map-platform-nginx-test",
        "scene-map-platform-web",
        "scene-map-platform-nginx-prod",
        "scene-map-platform-gateway-test",
        "scene-map-platform-gateway",
    )
    for name in legacy_names:
        if name == current_name or _docker_container_state(name) == "missing":
            continue
        info(f"gateway found legacy container: {name}; recreating with {current_name}")
        _stop_container_by_name(name, "gateway")
        run(["docker", "rm", name], cwd=ROOT, check=False)


def _gateway_config_mismatch_keys(container_name: str) -> list[str]:
    expected = _env_file_values(config.docker_env_path())
    current = _docker_container_env(container_name)
    return sorted(key for key, value in expected.items() if current.get(key) != value)


def _mismatch_text(keys: list[str]) -> str:
    if not keys:
        return "runtime env changed"
    preview = ", ".join(keys[:5])
    suffix = "" if len(keys) <= 5 else f", +{len(keys) - 5} more"
    return f"runtime env changed ({preview}{suffix})"


def _expected_port_available(container_name: str, port: int, label: str) -> bool:
    if not is_port_open(port):
        return True
    if port in _docker_container_host_ports(container_name):
        return True
    info(
        f"{label} skipped: port {port} is already in use by another service. "
        "Stop the conflicting service before restarting this target."
    )
    return False


def _docker_container_state(container_name: str) -> str:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Status}}", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return "missing"
    return result.stdout.strip() or "unknown"


def _normalize_log_target(target: str) -> str:
    value = (target or "backend").strip().lower()
    if value not in LOG_TARGETS:
        raise SystemExit(f"Unknown log target: {target}. Available: backend, frontend, gateway")
    return value


def _local_log_paths(cfg: dict, target: str) -> list[Path]:
    if target in PROCESS_TARGETS:
        return [_local_log_path(cfg, target)]
    return []


def _local_log_path(cfg: dict, target: str) -> Path:
    alias = _log_dir() / f"{target}.log"
    if alias.exists() or alias.is_symlink():
        return alias
    current = process_status(target, _runtime_dir(), _log_dir(), _hot_reload_port(cfg, target))
    return current.log_path


def _unmanaged_process_message(target: str, port: int) -> str:
    return (
        f"{target} 端口 {port} 已被非 manager 托管进程占用，无法接管该进程日志。"
        "请先停止占用该端口的进程，再执行 `just start local` 让 manager 重新托管。"
    )


def _ensure_local_log_available(cfg: dict, target: str) -> None:
    if target not in PROCESS_TARGETS:
        return
    port = _hot_reload_port(cfg, target)
    current = process_status(target, _runtime_dir(), _log_dir(), port)
    if current.state == "unmanaged-listening":
        raise SystemExit(_unmanaged_process_message(target, current.port))


def _tail_local_logs(paths: list[Path], lines: int, follow: bool) -> None:
    if not paths:
        return
    for path in paths:
        info(f"log file: {_display_path(path)}")
    cmd = ["tail", "-n", str(lines)]
    if follow:
        cmd.append("-F")
    cmd.extend(str(path) for path in paths)
    _run_log_command(cmd)


def _docker_single_container_logs(cfg: dict, target: str, lines: int, follow: bool) -> None:
    if target == "backend":
        container_name = _backend_container_name(cfg)
    elif target == "frontend":
        container_name = _frontend_container_name(cfg)
    else:
        container_name = _gateway_container_name(cfg)
    info(f"container log: {container_name}")
    cmd = ["docker", "logs", "--tail", str(lines)]
    if follow:
        cmd.append("-f")
    cmd.append(container_name)
    _run_log_command(cmd)


def _start_gateway(cfg: dict) -> None:
    port = int(config.local_config(cfg)["gateway"]["port"])
    container_name = _gateway_container_name(cfg)
    _remove_legacy_gateway_names(container_name)
    legacy_removed = _remove_legacy_compose_container(container_name, "gateway")
    if not legacy_removed and _docker_container_running(container_name):
        mismatch_keys = _gateway_config_mismatch_keys(container_name)
        if not mismatch_keys:
            info(f"gateway already running: {container_name} (port={port})")
            return
        info(
            f"gateway config changed: {container_name}; reconciling {_mismatch_text(mismatch_keys)}"
        )
    if not _expected_port_available(container_name, port, "gateway"):
        return
    try:
        compose(ROOT, ["up", "-d", "--build", _gateway_service_name()])
    except subprocess.CalledProcessError as exc:
        info(f"gateway failed to start via docker compose: exit={exc.returncode}")


def _stop_gateway(cfg: dict) -> None:
    container_name = _gateway_container_name(cfg)
    if not _docker_container_running(container_name):
        info(f"gateway already stopped: {container_name}")
        return
    try:
        compose(ROOT, ["stop", _gateway_service_name()])
        _stop_container_by_name(container_name, "gateway")
        info(f"gateway stopped: {container_name}")
    except subprocess.CalledProcessError as exc:
        info(f"gateway failed to stop via docker compose: exit={exc.returncode}")


def _start_docker_stack(cfg: dict) -> None:
    for label, container_name in (
        ("backend", _backend_container_name(cfg)),
        ("frontend", _frontend_container_name(cfg)),
        ("gateway", _gateway_container_name(cfg)),
    ):
        _remove_legacy_compose_container(container_name, label)
    gateway_container_name = _gateway_container_name(cfg)
    if _docker_container_running(gateway_container_name):
        mismatch_keys = _gateway_config_mismatch_keys(gateway_container_name)
        if mismatch_keys:
            info(
                f"gateway config changed: {gateway_container_name}; "
                f"recreating {_mismatch_text(mismatch_keys)}"
            )
            _remove_container_by_name(gateway_container_name, "gateway")
    gateway_port = int(config.local_config(cfg)["gateway"]["port"])
    if not _expected_port_available(gateway_container_name, gateway_port, "gateway"):
        return
    try:
        compose(ROOT, ["up", "-d", "--build", "backend", "frontend", "gateway"])
    except subprocess.CalledProcessError as exc:
        info(f"docker stack failed to start via docker compose: exit={exc.returncode}")


def _stop_docker_stack(cfg: dict) -> None:
    try:
        compose(ROOT, ["stop", "gateway", "frontend", "backend"])
    except subprocess.CalledProcessError as exc:
        info(f"docker stack failed to stop via docker compose: exit={exc.returncode}")
    for label, container_name in (
        ("gateway", _gateway_container_name(cfg)),
        ("frontend", _frontend_container_name(cfg)),
        ("backend", _backend_container_name(cfg)),
    ):
        _stop_container_by_name(container_name, label)


def _docker_status_line(cfg: dict, target: str) -> None:
    local = config.local_config(cfg)
    if target == "backend":
        container_name = _backend_container_name(cfg)
        port = config.BACKEND_CONTAINER_PORT
        state = _docker_container_state(container_name)
        info(f"backend: {state}, container={container_name}, internal_port={port}")
        return
    if target == "frontend":
        container_name = _frontend_container_name(cfg)
        port = config.FRONTEND_CONTAINER_PORT
        state = _docker_container_state(container_name)
        info(f"frontend: {state}, container={container_name}, internal_port={port}")
        return
    if target == "nginx":
        port = int(local["gateway"]["port"])
        container_name = _gateway_container_name(cfg)
        running = _docker_container_running(container_name)
        detail = ""
        if running:
            state = "running"
            published_ports = _docker_container_host_ports(container_name)
            env_port = _docker_container_env(container_name).get("GATEWAY_PORT")
            mismatches: list[str] = []
            if env_port != str(port):
                mismatches.append(f"env GATEWAY_PORT={env_port or '-'}")
            if port not in published_ports:
                ports_text = ",".join(str(item) for item in sorted(published_ports)) or "-"
                mismatches.append(f"published={ports_text}")
            if mismatches:
                state = "running(config-mismatch)"
                detail = f", {'; '.join(mismatches)}"
        elif is_port_open(port):
            state = "unmanaged-listening"
        else:
            state = "stopped"
        info(f"nginx: {state}, container={container_name}, port={port}{detail}")


def _local_status_line(cfg: dict, target: str) -> None:
    local = config.local_config(cfg)
    if target in PROCESS_TARGETS:
        port = _hot_reload_port(cfg, target)
        current = process_status(target, _runtime_dir(), _log_dir(), port)
        if current.state == "unmanaged-listening":
            info(
                f"{target}: unmanaged-listening, port={current.port}, log=unavailable, "
                "reason=端口已被非 manager 托管进程占用，无法接管日志"
            )
            return
        pid_text = f", pid={current.pid}" if current.pid is not None else ""
        run_text = f", run_id={current.run_id}" if current.run_id else ""
        info(
            f"{target}: {current.state}{pid_text}{run_text}, port={current.port}, "
            f"log={current.log_path.relative_to(ROOT)}"
        )
        return
    if target == "nginx":
        port = int(local["gateway"]["port"])
        container_name = _gateway_container_name(cfg)
        running = _docker_container_running(container_name)
        detail = ""
        if running:
            state = "running"
            published_ports = _docker_container_host_ports(container_name)
            env_port = _docker_container_env(container_name).get("GATEWAY_PORT")
            mismatches: list[str] = []
            if env_port != str(port):
                mismatches.append(f"env GATEWAY_PORT={env_port or '-'}")
            if port not in published_ports:
                ports_text = ",".join(str(item) for item in sorted(published_ports)) or "-"
                mismatches.append(f"published={ports_text}")
            if mismatches:
                state = "running(config-mismatch)"
                detail = f", {'; '.join(mismatches)}"
        elif is_port_open(port):
            state = "unmanaged-listening"
        else:
            state = "stopped"
        info(f"nginx: {state}, container={container_name}, port={port}{detail}")


def _current_run_kind(
    default: str = "local",
    *,
    fallback_config_path: str | Path | None = None,
) -> str:
    runtime = config.read_runtime()
    runtime_kind = runtime.get("run_kind")
    runtime_kind = (
        runtime_kind if isinstance(runtime_kind, str) and runtime_kind in RUN_KINDS else ""
    )
    cfg = _cfg_with_generated_local_overrides(
        _load_existing_run_config(
            log_missing=False,
            fallback_config_path=fallback_config_path,
        )
    )

    docker_app_running = _docker_app_container_running(cfg)
    local_app_running = _local_managed_process_running(cfg)
    if docker_app_running and not local_app_running:
        return "docker"
    if local_app_running and not docker_app_running:
        return "local"
    if runtime_kind:
        return runtime_kind
    return default


def _docker_app_container_running(cfg: dict) -> bool:
    return _docker_container_running(_backend_container_name(cfg)) or _docker_container_running(
        _frontend_container_name(cfg)
    )


def _local_managed_process_running(cfg: dict) -> bool:
    for target in PROCESS_TARGETS:
        port = _hot_reload_port(cfg, target)
        current = process_status(target, _runtime_dir(), _log_dir(), port)
        if current.state == "running":
            return True
    return False


def _record_run(
    kind: str,
    run_id: str | None = None,
    config_path: str | Path | None = None,
) -> None:
    values: dict[str, str] = {
        "mode": config.CONFIG_MODE,
        "run_kind": kind,
        "config_path": None,
    }
    if config_path is not None:
        values["run_config_path"] = str(config.resolve_config_path(config_path))
    if run_id:
        values["run_id"] = run_id
    config.update_runtime(values)


def _app_running_for_config(cfg: dict) -> bool:
    return _docker_app_container_running(cfg) or _local_managed_process_running(cfg)


def _resolve_start_config_path(
    *,
    generate: bool,
    config_path: str | Path | None,
) -> Path:
    if not generate and config_path is not None:
        raise SystemExit("--no-generate cannot be used with --config")
    if not generate:
        return config.generated_config_path()
    return config.resolve_config_path(config_path)


def _resolve_restart_config_path(
    *,
    generate: bool,
    config_path: str | Path | None,
) -> Path:
    if not generate and config_path is not None:
        raise SystemExit("--no-generate cannot be used with --config")
    if not generate:
        return config.generated_config_path()
    if config_path is not None:
        return config.resolve_config_path(config_path)
    return config.active_config_path()


def _load_restart_target_config(config_path: Path) -> None:
    try:
        config.load_config(config.CONFIG_MODE, config_path=config_path)
        return
    except SystemExit as exc:
        generated_path = config.generated_config_path()
        if config_path == generated_path and generated_path != config.DEFAULT_CONFIG_PATH:
            info(
                f"restart config file is missing: {_display_path(config_path)}; "
                "using existing generated config files"
            )
            return
        if config_path != config.DEFAULT_CONFIG_PATH:
            info(
                f"restart config file is missing: {_display_path(config_path)}; "
                f"falling back to {_display_path(config.DEFAULT_CONFIG_PATH)}"
            )
            config.load_config(config.CONFIG_MODE, config_path=config.DEFAULT_CONFIG_PATH)
            return
        raise exc


def start(
    kind: str = "local",
    *,
    generate: bool = True,
    config_path: str | Path | None = None,
) -> None:
    if kind not in RUN_KINDS:
        raise SystemExit(f"Unknown start kind: {kind}. Available: local, docker")
    resolved_config_path = _resolve_start_config_path(generate=generate, config_path=config_path)
    if not generate:
        _ensure_generated_config(kind)
    if kind == "local":
        _ensure_local_dependencies()
    current_cfg = _cfg_with_generated_local_overrides(
        _load_existing_run_config(fallback_config_path=resolved_config_path)
    )
    current_kind = _current_run_kind(fallback_config_path=resolved_config_path)
    active_config_path = config.active_config_path()
    stopped_current_run = False
    if resolved_config_path != active_config_path and _app_running_for_config(current_cfg):
        info(
            f"switching config: {_display_path(active_config_path)} -> "
            f"{_display_path(resolved_config_path)}"
        )
        stop(fallback_config_path=resolved_config_path)
        stopped_current_run = True
    if current_kind != kind and not stopped_current_run:
        info(f"switching run kind: {current_kind} -> {kind}")
        stop(fallback_config_path=resolved_config_path)
    if generate:
        env_paths = config.render_env(
            config.CONFIG_MODE,
            run_kind=kind,
            config_path=resolved_config_path,
        )
        cfg = config.load_config(config.CONFIG_MODE, config_path=resolved_config_path)
    else:
        env_paths = config.RenderedEnvPaths(
            backend=config.backend_env_path(),
            backend_config=config.generated_backend_config_path(),
            frontend=config.frontend_env_path(),
            docker=config.docker_env_path(),
            runtime=config.runtime_path(),
        )
        cfg = _cfg_with_generated_local_overrides(
            config.load_config(config.CONFIG_MODE, config_path=resolved_config_path)
        )
    run_id = _new_run_id()
    _log_dir().mkdir(parents=True, exist_ok=True)
    action = "Generated env" if generate else "Using existing generated env"
    info(
        f"{action}: "
        f"backend={env_paths.backend.relative_to(ROOT)}, "
        f"frontend={env_paths.frontend.relative_to(ROOT)}, "
        f"docker={env_paths.docker.relative_to(ROOT)}, "
        f"runtime={env_paths.runtime.relative_to(ROOT)}"
    )
    if kind == "docker":
        _record_run(kind, run_id, resolved_config_path)
        info(f"Generated run_id: {run_id}")
        _start_docker_stack(cfg)
        status()
        return
    _record_run(kind, config_path=resolved_config_path)
    if any(item in PROCESS_TARGETS for item in SERVICE_TARGETS):
        info(f"Prepared run_id for newly started local processes: {run_id}")
    for item in SERVICE_TARGETS:
        if item in PROCESS_TARGETS:
            spec = _spec_for(
                cfg,
                item,
                generate=generate,
                config_path=resolved_config_path,
            )
            current = start_process(spec, _runtime_dir(), _log_dir(), run_id)
            if current.state == "running":
                info(
                    f"{item} running: pid={current.pid}, run_id={current.run_id}, port={current.port}, "
                    f"log={current.log_path.relative_to(ROOT)}"
                )
            elif current.state == "unmanaged-listening":
                info(
                    f"{item} 未启动：{_unmanaged_process_message(item, current.port)}"
                )
            else:
                info(
                    f"{item} did not reach running state; check {current.log_path.relative_to(ROOT)}"
                )
        elif item == "nginx":
            _start_gateway(cfg)
    status()


def stop(*, fallback_config_path: str | Path | None = None) -> None:
    kind = _current_run_kind(fallback_config_path=fallback_config_path)
    cfg = _cfg_with_generated_local_overrides(
        _load_existing_run_config(fallback_config_path=fallback_config_path)
    )
    _log_dir().mkdir(parents=True, exist_ok=True)
    if kind == "docker":
        _stop_docker_stack(cfg)
        return
    for item in reversed(SERVICE_TARGETS):
        if item in PROCESS_TARGETS:
            port = _hot_reload_port(cfg, item)
            current = stop_process(item, _runtime_dir(), _log_dir(), port)
            run_text = f", run_id={current.run_id}" if current.run_id else ""
            info(
                f"{item}: {current.state}{run_text}, port={current.port}, "
                f"log={current.log_path.relative_to(ROOT)}"
            )
        elif item == "nginx":
            _stop_gateway(cfg)


def status() -> None:
    kind = _current_run_kind()
    cfg = _cfg_with_generated_local_overrides(_load_existing_run_config())
    _log_dir().mkdir(parents=True, exist_ok=True)
    info(f"mode={config.CONFIG_MODE}, run_kind={kind}, target=all")
    info(f"run_config_path={_display_path(config.active_config_path())}")
    info(f"generated_config_path={_display_path(config.generated_config_path())}")
    info(f"public_base_url={config.public_base_url(cfg)}")
    for item in SERVICE_TARGETS:
        if kind == "docker":
            _docker_status_line(cfg, item)
        else:
            _local_status_line(cfg, item)


def logs(target: str = "backend", *, lines: int = 200, follow: bool = True) -> None:
    target = _normalize_log_target(target)
    if lines <= 0:
        raise SystemExit("--lines must be greater than 0")
    kind = _current_run_kind()
    cfg = _cfg_with_generated_local_overrides(_load_existing_run_config())
    info(
        f"showing logs: run_kind={kind}, target={target}, "
        f"lines={lines}, follow={'yes' if follow else 'no'}"
    )
    if kind == "docker":
        _docker_single_container_logs(cfg, target, lines, follow)
        return
    if target == "gateway":
        _docker_single_container_logs(cfg, target, lines, follow)
        return
    _ensure_local_log_available(cfg, target)
    _tail_local_logs(_local_log_paths(cfg, target), lines, follow)


def restart(
    *,
    generate: bool = True,
    config_path: str | Path | None = None,
) -> None:
    resolved_config_path = _resolve_restart_config_path(generate=generate, config_path=config_path)
    if generate:
        _load_restart_target_config(resolved_config_path)
    kind = _current_run_kind(fallback_config_path=resolved_config_path)
    if kind == "local":
        _ensure_local_dependencies()
    stop(fallback_config_path=resolved_config_path)
    start(kind, generate=generate, config_path=resolved_config_path)
