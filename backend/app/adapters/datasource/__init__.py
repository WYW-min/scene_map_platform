from __future__ import annotations

from functools import lru_cache
from typing import Any, Mapping

from app.adapters.datasource.base import (
    DataSourceConnectionConfig,
    DataSourceHealthStatus,
    DataSourceProvider,
)
from app.adapters.datasource.implements.clickhouse import ClickHouseProvider
from app.adapters.datasource.implements.static import StaticSampleProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.services.cleanup.durations import parse_duration_seconds


@lru_cache
def get_data_source_provider(connection_code: str | None = None) -> DataSourceProvider:
    connection = get_data_source_connection_config(connection_code)
    if connection.provider == "static":
        return StaticSampleProvider(
            connection_code=connection.connection_code,
            display_name=connection.label,
        )
    if connection.provider == "clickhouse":
        return _clickhouse_provider(connection)
    raise SceneMapError("CONFIG_ERROR", f"未知数据源适配器：{connection.provider}")


def iter_data_source_providers() -> list[DataSourceProvider]:
    if not settings.datasource_connections:
        raise SceneMapError("CONFIG_ERROR", "数据源连接注册表不能为空", status_code=500)
    return [
        get_data_source_provider(connection_code)
        for connection_code in settings.datasource_connections
    ]


def get_data_source_connection_config(
    connection_code: str | None = None,
) -> DataSourceConnectionConfig:
    code = (connection_code or settings.datasource_default).strip()
    if not code:
        raise SceneMapError("CONFIG_ERROR", "数据源默认连接不能为空", status_code=500)
    raw = settings.datasource_connections.get(code)
    if not isinstance(raw, Mapping):
        raise SceneMapError("CONFIG_ERROR", f"数据源连接未注册：{code}", status_code=500)
    provider = str(raw.get("provider") or "").strip().lower()
    if not provider:
        raise SceneMapError("CONFIG_ERROR", f"数据源连接缺少 provider：{code}", status_code=500)
    display_name = str(raw.get("display_name") or "").strip()
    root = str(raw.get("root") or "").strip()
    return DataSourceConnectionConfig(
        connection_code=code,
        provider=provider,
        display_name=display_name,
        root=root,
        options=dict(raw),
    )


def _clickhouse_provider(connection: DataSourceConnectionConfig) -> ClickHouseProvider:
    options = connection.options
    return ClickHouseProvider(
        connection_code=connection.connection_code,
        display_name=connection.label,
        host=_required_text(options, "host", connection.connection_code),
        port=int(options.get("port") or 8123),
        database=_required_root(connection),
        username=str(options.get("user") or ""),
        password=str(options.get("password") or ""),
        timeout=float(
            parse_duration_seconds(
                options.get("request_timeout") or "5S",
                field_name=f"datasource.connections.{connection.connection_code}.request_timeout",
            )
        ),
    )


def _required_text(options: Mapping[str, Any], key: str, connection_code: str) -> str:
    value = str(options.get(key) or "").strip()
    if not value:
        raise SceneMapError(
            "CONFIG_ERROR",
            f"数据源连接 {connection_code} 缺少 {key}",
            status_code=500,
        )
    return value


def _required_root(connection: DataSourceConnectionConfig) -> str:
    if not connection.root:
        raise SceneMapError(
            "CONFIG_ERROR",
            f"数据源连接 {connection.connection_code} 缺少 root",
            status_code=500,
        )
    return connection.root


__all__ = [
    "ClickHouseProvider",
    "DataSourceConnectionConfig",
    "DataSourceHealthStatus",
    "DataSourceProvider",
    "StaticSampleProvider",
    "get_data_source_connection_config",
    "get_data_source_provider",
    "iter_data_source_providers",
]
