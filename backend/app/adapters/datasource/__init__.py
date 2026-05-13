from __future__ import annotations

from app.adapters.datasource.base import DataSourceHealthStatus, DataSourceProvider
from app.adapters.datasource.implements.clickhouse import ClickHouseProvider
from app.adapters.datasource.implements.static import StaticSampleProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError


def get_data_source_provider() -> DataSourceProvider:
    provider = settings.scene_map_datasource_provider.strip().lower()
    if provider == "static":
        return StaticSampleProvider()
    if provider == "clickhouse":
        return ClickHouseProvider()
    raise SceneMapError("CONFIG_ERROR", f"未知数据源适配器：{settings.scene_map_datasource_provider}")


__all__ = [
    "ClickHouseProvider",
    "DataSourceHealthStatus",
    "DataSourceProvider",
    "StaticSampleProvider",
    "get_data_source_provider",
]
