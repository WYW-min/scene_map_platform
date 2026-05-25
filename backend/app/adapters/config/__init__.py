from __future__ import annotations

import os
from functools import cache
from pathlib import Path

from app.adapters.config.base import ConfigHealthStatus, ConfigProvider
from app.adapters.config.implements.local import LocalConfigProvider
from app.adapters.config.implements.nacos import NacosBootstrap, NacosConfigProvider


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


def _local_config_path_and_format(config_format: str) -> tuple[str, str]:
    raw_path = os.getenv("SCENE_MAP_LOCAL_CONFIG_PATH")
    if raw_path:
        return raw_path, config_format
    for candidate_format in (config_format, "toml", "yaml", "json"):
        suffix = "yaml" if candidate_format == "yaml" else candidate_format
        path = Path(f".generated/backend.{suffix}")
        if path.exists():
            return str(path), candidate_format
    return ".generated/backend.toml", config_format


@cache
def get_config_provider() -> ConfigProvider:
    provider = os.getenv("SCENE_MAP_CONFIG_PROVIDER", "local").strip().lower()
    config_format = os.getenv("SCENE_MAP_BACKEND_CONFIG_FORMAT", "toml").strip().lower()
    if provider == "local":
        path, detected_format = _local_config_path_and_format(config_format)
        return LocalConfigProvider(path, config_format=detected_format)
    if provider == "nacos":
        return NacosConfigProvider(
            NacosBootstrap(
                server_addr=os.getenv("NACOS_SERVER_ADDR", ""),
                namespace=os.getenv("NACOS_NAMESPACE", ""),
                group=os.getenv("NACOS_GROUP", "DEFAULT_GROUP"),
                data_id=os.getenv("NACOS_DATA_ID", "backend"),
                username=os.getenv("NACOS_USERNAME", ""),
                password=os.getenv("NACOS_PASSWORD", ""),
                access_key=os.getenv("NACOS_ACCESS_KEY", ""),
                secret_key=os.getenv("NACOS_SECRET_KEY", ""),
                timeout_seconds=_env_float("NACOS_TIMEOUT_SECONDS", 5.0),
            ),
            config_format=config_format,
        )
    raise ValueError(f"unknown config provider: {provider}")


__all__ = [
    "ConfigHealthStatus",
    "ConfigProvider",
    "LocalConfigProvider",
    "NacosBootstrap",
    "NacosConfigProvider",
    "get_config_provider",
]
