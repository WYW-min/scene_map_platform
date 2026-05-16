from __future__ import annotations

from app.adapters.datasource.base import DataSourceHealthStatus, DataSourceProvider
from app.adapters.datasource.resource_catalog import FIELD_CATALOG


class StaticSampleProvider(DataSourceProvider):
    provider_name = "static"

    def list_fields(self, data_source: str) -> list[dict]:
        return [dict(item) for item in FIELD_CATALOG.get(data_source, FIELD_CATALOG["数据源A"])]

    def list_data_sources(self) -> list[dict]:
        return [
            {
                "source_type": "clickhouse",
                "source_name": name,
                "source_table": name,
                "description": "ClickHouse 字段候选当前由本地 mock 提供。",
            }
            for name in FIELD_CATALOG
        ]

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        return self.build_health_status(
            status="healthy",
            latency_ms=0.0,
            message="Static data source provider is ready.",
            details={"catalog_size": len(FIELD_CATALOG)},
        )
