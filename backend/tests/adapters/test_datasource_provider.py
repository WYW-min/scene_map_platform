from __future__ import annotations

from typing import Sequence, cast

import pytest
from sqlalchemy.orm import Session

from app.adapters.datasource.base import DataSourceSample
from app.adapters.datasource import (
    ClickHouseProvider,
    DataSourceProvider,
    StaticSampleProvider,
    get_data_source_provider,
)
from app.core.config import settings
from app.services.project import ProjectService


class FakeDataSourceProvider(DataSourceProvider):
    provider_name = "fake"

    def list_data_sources(self) -> list[dict]:
        return [
            {
                "connection_code": "fake_connection",
                "source_name": "fake_source",
                "source_identifier": "fake_source",
                "description": "fake",
            }
        ]

    def list_fields(self, data_source: str) -> list[dict]:
        return [
            {
                "source_field_name": f"{data_source}_id",
                "field_type": "string",
                "default_label": "fake id",
            }
        ]

    def matching_sample_count(self, data_source: str, conditions: Sequence, *, limit: int) -> int:
        del data_source, conditions
        return limit

    def matching_samples(
        self,
        data_source: str,
        conditions: Sequence,
        *,
        limit: int,
        fields: Sequence[str] | None = None,
    ) -> list[DataSourceSample]:
        del conditions, fields
        return [
            DataSourceSample(
                source_sample_id=f"{data_source}-1",
                values={},
                prediction_method="",
                predicted_level_2="",
                predicted_level_3="",
            )
        ][:limit]


def test_datasource_factory_uses_static_provider_by_config(monkeypatch) -> None:
    monkeypatch.setattr(settings, "datasource_default", "static_local")
    monkeypatch.setattr(
        settings,
        "datasource_connections",
        {"static_local": {"provider": "static", "display_name": "本地静态数据源"}},
    )
    get_data_source_provider.cache_clear()

    provider = get_data_source_provider()

    assert isinstance(provider, StaticSampleProvider)
    assert any(
        item["source_identifier"] == "ODS_print_records" for item in provider.list_data_sources()
    )
    get_data_source_provider.cache_clear()


def test_datasource_factory_uses_clickhouse_provider_by_config(monkeypatch) -> None:
    monkeypatch.setattr(settings, "datasource_default", "ck_local")
    monkeypatch.setattr(
        settings,
        "datasource_connections",
        {
            "ck_local": {
                "provider": "clickhouse",
                "display_name": "ClickHouse 本地适配层",
                "root": "scene_map_platform_adapter",
                "host": "127.0.0.1",
                "port": 8123,
            }
        },
    )
    get_data_source_provider.cache_clear()

    provider = get_data_source_provider()

    assert isinstance(provider, ClickHouseProvider)
    assert provider.connection_code == "ck_local"
    get_data_source_provider.cache_clear()


def test_datasource_factory_rejects_missing_connection(monkeypatch) -> None:
    monkeypatch.setattr(settings, "datasource_default", "missing")
    monkeypatch.setattr(settings, "datasource_connections", {})
    get_data_source_provider.cache_clear()

    with pytest.raises(Exception) as exc_info:
        get_data_source_provider()
    assert getattr(exc_info.value, "code", "") == "CONFIG_ERROR"
    get_data_source_provider.cache_clear()


def test_project_service_depends_on_provider_contract() -> None:
    service = ProjectService(
        cast(Session, None),
        data_source_provider=FakeDataSourceProvider(),
    )

    sources = service.list_data_sources()
    fields = service.list_source_fields("fake_source")

    assert sources[0].source_identifier == "fake_source"
    assert fields[0].source_field_name == "fake_source_id"


def test_static_provider_does_not_expose_dependency_health_check() -> None:
    assert not hasattr(StaticSampleProvider(), "health_check")
