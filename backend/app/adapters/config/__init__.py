from __future__ import annotations

import os
from functools import cache

from app.adapters.config.base import ConfigHealthStatus, ConfigProvider
from app.adapters.config.implements.local import LocalConfigProvider
from app.adapters.config.implements.nacos import NacosBootstrap, NacosConfigProvider


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


@cache
def get_config_provider() -> ConfigProvider:
    provider = os.getenv("SCENE_MAP_CONFIG_PROVIDER", "local").strip().lower()
    if provider == "local":
        return LocalConfigProvider(
            os.getenv("SCENE_MAP_LOCAL_CONFIG_PATH", ".generated/backend.toml")
        )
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
            )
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
