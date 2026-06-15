from __future__ import annotations

import tomllib
from copy import deepcopy
from pathlib import Path

from manager.common.constants import RUN_MODES, RunMode
from manager.config.artifacts import paths as config_paths
from manager.config.schema.common import raise_config_error
from manager.config.schema.config import OuterConfig
from pydantic import ValidationError


def load_config(mode: str = config_paths.CONFIG_MODE, config_path: str | Path | None = None) -> dict:
    path = config_paths.resolve_config_path(config_path, mode=mode)
    if not path.exists():
        raise SystemExit(f"Config file does not exist: {path}")
    with path.open("rb") as f:
        raw = tomllib.load(f)
    try:
        return OuterConfig.model_validate(raw).model_dump(mode="python", exclude_none=True)
    except ValidationError as exc:
        raise_config_error(str(path), exc)


def runtime_config(cfg: dict) -> dict:
    return cfg["runtime"]


def startup_config(cfg: dict) -> dict:
    if "startup" in cfg:
        return cfg["startup"]
    return cfg.get("config", {})


def _startup_config_prefix(cfg: dict) -> str:
    return "startup" if "startup" in cfg else "config"


def manager_config(cfg: dict) -> dict:
    if "manager" in cfg:
        return cfg["manager"]
    local = cfg.get("local", {})
    return {
        "gateway": local.get("gateway", {}),
        "run": {
            "local": local.get("hot_reload", {}),
            "docker": {
                "backend_container": local.get("containers", {}).get("backend"),
                "frontend_container": local.get("containers", {}).get("frontend"),
            },
        },
    }


def local_config(cfg: dict) -> dict:
    if cfg.get("local"):
        return cfg["local"]
    manager = manager_config(cfg)
    gateway = manager.get("gateway", {})
    run = manager.get("run", {})
    local_run = run.get("local", {})
    docker_run = run.get("docker", {})
    return {
        "gateway": {
            "port": gateway.get("port", 8080),
            "container_name": gateway.get("container_name", "scene-map-platform-gateway-dev"),
        },
        "hot_reload": {
            "backend_port": local_run.get("backend_port", 8000),
            "frontend_port": local_run.get("frontend_port", 5173),
        },
        "containers": {
            "backend": docker_run.get(
                "backend_container",
                "scene-map-platform-backend-dev",
            ),
            "frontend": docker_run.get(
                "frontend_container",
                "scene-map-platform-frontend-dev",
            ),
        },
    }


def test_config(cfg: dict) -> dict:
    if "test" in cfg:
        return cfg["test"]
    return cfg.get("local", {}).get("test", {})


def local_backend_port(cfg: dict) -> int:
    return int(local_config(cfg)["hot_reload"]["backend_port"])


def local_frontend_port(cfg: dict) -> int:
    return int(local_config(cfg)["hot_reload"]["frontend_port"])


def local_container_name(cfg: dict, target: str) -> str:
    return str(local_config(cfg)["containers"][target])


def default_run_kind(cfg: dict) -> str:
    kind = (
        str(manager_config(cfg).get("default_run_kind", RunMode.LOCAL.value)).strip()
        or RunMode.LOCAL.value
    )
    if kind not in RUN_MODES:
        raise SystemExit(
            f"Unknown manager.default_run_kind: {kind}. Available: {', '.join(RUN_MODES)}"
        )
    return kind


def _deep_merge(base: dict, overrides: dict) -> dict:
    result = deepcopy(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def apply_runtime_overrides(cfg: dict, overrides: dict | None = None) -> dict:
    if not overrides:
        return cfg
    next_cfg = deepcopy(cfg)
    next_cfg["runtime"] = _deep_merge(next_cfg["runtime"], overrides)
    return next_cfg


def apply_config_provider_override(cfg: dict, provider: str | None = None) -> dict:
    if not provider:
        return cfg
    next_cfg = deepcopy(cfg)
    target = "startup" if "startup" in next_cfg or "config" not in next_cfg else "config"
    next_cfg.setdefault(target, {})["provider"] = provider
    return next_cfg


EXTERNAL_TEST_RUNTIME_OVERRIDES = {
    "auth": {"provider": "unified"},
    "datasource": {"default_connection": "ck_local"},
}
EXTERNAL_TEST_RUNTIME_OVERRIDE_LABEL = "auth.provider=unified,datasource.default_connection=ck_local"


def public_base_url(cfg: dict) -> str:
    app = runtime_config(cfg)["app"]
    if app.get("public_base_url"):
        return str(app["public_base_url"]).rstrip("/")
    scheme = app.get("public_scheme", "http")
    host = app["public_host"]
    port = int(local_config(cfg)["gateway"]["port"])
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"
