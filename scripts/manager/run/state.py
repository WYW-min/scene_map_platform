from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from pathlib import Path

from manager import config
from manager.common import info
from manager.common.constants import (
    PROCESS_TARGETS as _PROCESS_TARGETS,
    RUN_MODES as _RUN_MODES,
    RunMode,
    SERVICE_BACKEND,
    SERVICE_FRONTEND,
)
from manager.run.runtime.docker import (
    docker_container_env,
    docker_container_host_ports,
    docker_container_running,
    docker_container_state,
    ensure_docker_generated_upstreams,
    expected_docker_upstreams,
)
from manager.run.runtime.process import process_status

ROOT = Path(__file__).resolve().parents[3]
GENERATED_DIR = ROOT / ".generated"
LOG_DIR = ROOT / "logs" / "server"


def runtime_dir() -> Path:
    return GENERATED_DIR


def log_dir() -> Path:
    return LOG_DIR


def new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def env_file_values(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key] = value
    return values


def cfg_with_generated_local_overrides(cfg: dict) -> dict:
    next_cfg = deepcopy(cfg)
    local = config.local_config(next_cfg)
    docker_env = env_file_values(config.docker_env_path())

    gateway_port = docker_env.get("GATEWAY_PORT")
    if gateway_port:
        if "manager" in next_cfg:
            next_cfg.setdefault("manager", {}).setdefault("gateway", {})["port"] = int(gateway_port)
        else:
            local["gateway"]["port"] = int(gateway_port)
    return next_cfg


def hot_reload_port(cfg: dict, target: str) -> int:
    key = f"{target}_port"
    return int(config.local_config(cfg)["hot_reload"][key])


def load_config(config_path: str | Path | None = None) -> dict:
    path = config_path if config_path is not None else config.active_config_path()
    return config.load_config(config.CONFIG_MODE, config_path=path)


def load_existing_run_config(
    *,
    log_missing: bool = True,
    fallback_config_path: str | Path | None = None,
) -> dict:
    try:
        return load_config()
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
                f"active config file is missing: {display_path(active_path)}; "
                f"falling back to {display_path(fallback_path)} for service metadata"
            )
        try:
            return config.load_config(config.CONFIG_MODE, config_path=fallback_path)
        except SystemExit:
            raise exc


def ensure_generated_config(kind: str) -> None:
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
    if kind == RunMode.DOCKER.value and not config.docker_env_path().exists():
        raise SystemExit("--no-generate docker start requires docker/.generated/env")
    if kind == RunMode.DOCKER.value:
        ensure_docker_generated_upstreams()


def ensure_local_dependencies() -> None:
    vite_bin = ROOT / "frontend" / "node_modules" / ".bin" / "vite"
    if vite_bin.exists():
        return
    raise SystemExit(
        "frontend dependencies are missing; run `just install frontend` before `just start`."
    )


def gateway_container_name(cfg: dict) -> str:
    gateway = config.local_config(cfg).get("gateway", {})
    return str(gateway.get("container_name", "scene-map-platform-gateway-dev"))


def backend_container_name(cfg: dict) -> str:
    return config.local_container_name(cfg, SERVICE_BACKEND)


def frontend_container_name(cfg: dict) -> str:
    return config.local_container_name(cfg, SERVICE_FRONTEND)


def docker_container_running_for(container_name: str) -> bool:
    return docker_container_running(ROOT, container_name)


def docker_container_env_for(container_name: str) -> dict[str, str]:
    return docker_container_env(ROOT, container_name)


def docker_container_host_ports_for(container_name: str) -> set[int]:
    return docker_container_host_ports(ROOT, container_name)


def docker_container_state_for(container_name: str) -> str:
    return docker_container_state(ROOT, container_name)


def current_run_kind(
    default: str = RunMode.LOCAL.value,
    *,
    fallback_config_path: str | Path | None = None,
) -> str:
    runtime = config.read_runtime()
    runtime_kind = runtime.get("run_kind")
    runtime_kind = (
        runtime_kind if isinstance(runtime_kind, str) and runtime_kind in _RUN_MODES else ""
    )
    cfg = cfg_with_generated_local_overrides(
        load_existing_run_config(
            log_missing=False,
            fallback_config_path=fallback_config_path,
        )
    )

    docker_app_running = docker_app_container_running(cfg)
    local_app_running = local_managed_process_running(cfg)
    if docker_app_running and not local_app_running:
        return RunMode.DOCKER.value
    if local_app_running and not docker_app_running:
        return RunMode.LOCAL.value
    if runtime_kind:
        return runtime_kind
    return default


def docker_app_container_running(cfg: dict) -> bool:
    return docker_container_running_for(backend_container_name(cfg)) or docker_container_running_for(
        frontend_container_name(cfg)
    )


def local_managed_process_running(cfg: dict) -> bool:
    for target in _PROCESS_TARGETS:
        port = hot_reload_port(cfg, target)
        current = process_status(target, runtime_dir(), log_dir(), port)
        if current.state == "running":
            return True
    return False


def record_run(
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


def app_running_for_config(cfg: dict) -> bool:
    return docker_app_container_running(cfg) or local_managed_process_running(cfg)


def resolve_start_config_path(
    *,
    generate: bool,
    config_path: str | Path | None,
) -> Path:
    if not generate and config_path is not None:
        raise SystemExit("--no-generate cannot be used with --config")
    if not generate:
        return config.generated_config_path()
    return config.resolve_config_path(config_path)


def resolve_restart_config_path(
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


def load_restart_target_config(config_path: Path) -> None:
    try:
        config.load_config(config.CONFIG_MODE, config_path=config_path)
        return
    except SystemExit as exc:
        generated_path = config.generated_config_path()
        if config_path == generated_path and generated_path != config.DEFAULT_CONFIG_PATH:
            info(
                f"restart config file is missing: {display_path(config_path)}; "
                "using existing generated config files"
            )
            return
        if config_path != config.DEFAULT_CONFIG_PATH:
            info(
                f"restart config file is missing: {display_path(config_path)}; "
                f"falling back to {display_path(config.DEFAULT_CONFIG_PATH)}"
            )
            config.load_config(config.CONFIG_MODE, config_path=config.DEFAULT_CONFIG_PATH)
            return
        raise exc


def expected_docker_upstreams_for_current_config() -> dict[str, str]:
    return expected_docker_upstreams()
