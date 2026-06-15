from __future__ import annotations

from pathlib import Path

from manager.common.constants import (
    ConfigProvider,
    RUN_MODES,
    RunMode,
    SERVICE_BACKEND,
    SERVICE_FRONTEND,
)
from manager.config.artifacts import paths as config_paths
from manager.config.compile.payload import _backend_config_payload
from manager.config.compile.renderers import _render_backend_config
from manager.config.schema.models import ConfigBundle
from manager.config.schema.values import _nginx_client_max_body_size
from manager.config.source.loader import (
    apply_config_provider_override,
    apply_runtime_overrides,
    load_config,
    local_backend_port,
    local_config,
    local_container_name,
    local_frontend_port,
    public_base_url,
    runtime_config,
)
from manager.config.source.startup import (
    _config_provider,
    _nacos_bootstrap_lines,
    backend_config_format,
)


def _backend_upstream(cfg: dict) -> str:
    return f"host.docker.internal:{local_backend_port(cfg)}"


def _frontend_upstream(cfg: dict) -> str:
    return f"host.docker.internal:{local_frontend_port(cfg)}"


def build_config_bundle(
    mode: str = config_paths.CONFIG_MODE,
    run_kind: str = RunMode.LOCAL.value,
    runtime_overrides: dict | None = None,
    config_path: str | Path | None = None,
    config_provider_override: str | None = None,
) -> ConfigBundle:
    if run_kind not in RUN_MODES:
        raise SystemExit(
            f"Unknown local run mode: {run_kind}. Available: {', '.join(RUN_MODES)}"
        )
    resolved_config_path = config_paths.resolve_config_path(config_path, mode=mode)
    cfg = apply_runtime_overrides(
        load_config(mode, config_path=resolved_config_path),
        runtime_overrides,
    )
    cfg = apply_config_provider_override(cfg, config_provider_override)
    config_provider = _config_provider(cfg)
    config_format = backend_config_format(cfg)
    backend_config_filename = config_paths.backend_config_path(config_format).name
    local = local_config(cfg)
    runtime = runtime_config(cfg)
    dependency_health = runtime.get("dependency_health", {})
    runtime_instance = runtime.get("runtime_instance", {})
    backend_hot_reload_port = local_backend_port(cfg)
    if run_kind == RunMode.DOCKER.value:
        backend_upstream = f"{SERVICE_BACKEND}:{config_paths.BACKEND_CONTAINER_PORT}"
        frontend_upstream = f"{SERVICE_FRONTEND}:{config_paths.FRONTEND_CONTAINER_PORT}"
    else:
        backend_upstream = _backend_upstream(cfg)
        frontend_upstream = _frontend_upstream(cfg)
    gateway_port = int(local["gateway"]["port"])
    if config_provider == ConfigProvider.NACOS.value:
        backend_lines = _nacos_bootstrap_lines(cfg)
    else:
        local_backend_config_path = config_paths.backend_config_path(config_format)
        backend_runtime_config_path = (
            f"/app/.generated/{local_backend_config_path.name}"
            if run_kind == RunMode.DOCKER.value
            else str(local_backend_config_path)
        )
        backend_lines = [
            f"SCENE_MAP_CONFIG_PROVIDER={ConfigProvider.LOCAL.value}",
            f"SCENE_MAP_BACKEND_CONFIG_FORMAT={config_format}",
            f"SCENE_MAP_LOCAL_CONFIG_PATH={backend_runtime_config_path}",
        ]
    backend_config_payload = _backend_config_payload(
        cfg,
        dependency_health,
        runtime_instance,
    )
    backend_config = _render_backend_config(backend_config_payload, config_format)

    frontend_lines: list[str] = []
    gateway_client_max_body_size = _nginx_client_max_body_size(
        runtime.get("file_storage", {}).get("upload_max_size", "10M")
    )

    docker_lines = [
        f"GATEWAY_PORT={gateway_port}",
        f"GATEWAY_CLIENT_MAX_BODY_SIZE={gateway_client_max_body_size}",
        f"GATEWAY_CONTAINER_NAME={local['gateway']['container_name']}",
        f"BACKEND_CONTAINER_NAME={local_container_name(cfg, 'backend')}",
        f"FRONTEND_CONTAINER_NAME={local_container_name(cfg, 'frontend')}",
        f"BACKEND_CONFIG_FILE_NAME={backend_config_filename}",
        f"BACKEND_UPSTREAM={backend_upstream}",
        f"FRONTEND_UPSTREAM={frontend_upstream}",
    ]
    if run_kind == RunMode.LOCAL.value:
        frontend_lines.extend(
            [
                f"FRONTEND_DEV_SERVER_PORT={local_frontend_port(cfg)}",
                f"VITE_BACKEND_PROXY_TARGET=http://127.0.0.1:{backend_hot_reload_port}",
            ]
        )
    return ConfigBundle(
        mode=mode,
        run_kind=run_kind,
        config_path=resolved_config_path,
        backend_config_format=config_format,
        backend_config_filename=backend_config_filename,
        backend_env_lines=backend_lines,
        backend_config_text=backend_config,
        frontend_env_lines=frontend_lines,
        docker_env_lines=docker_lines,
        metadata={
            "config_provider": config_provider,
            "public_base_url": public_base_url(cfg),
            "gateway_port": gateway_port,
        },
    )
