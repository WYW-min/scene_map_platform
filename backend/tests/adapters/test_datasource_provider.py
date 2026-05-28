from __future__ import annotations

from typing import Sequence, cast

from sqlalchemy.orm import Session

from app.adapters.datasource.base import DataSourceSample
from app.adapters.datasource import (
    ClickHouseProvider,
    DataSourceProvider,
    StaticSampleProvider,
    get_data_source_provider,
)
from app.core.config import settings
from app.services.projects import ProjectService


class FakeDataSourceProvider(DataSourceProvider):
    provider_name = "fake"

    def list_data_sources(self) -> list[dict]:
        return [
            {
                "source_type": "clickhouse",
                "source_name": "fake_source",
                "source_table": "fake_source",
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
    monkeypatch.setattr(settings, "scene_map_datasource_provider", "static")

    provider = get_data_source_provider()

    assert isinstance(provider, StaticSampleProvider)
    assert any(item["source_table"] == "ODS_print_records" for item in provider.list_data_sources())


def test_datasource_factory_uses_clickhouse_provider_by_config(monkeypatch) -> None:
    monkeypatch.setattr(settings, "scene_map_datasource_provider", "clickhouse")

    provider = get_data_source_provider()

    assert isinstance(provider, ClickHouseProvider)


def test_project_service_depends_on_provider_contract() -> None:
    service = ProjectService(
        cast(Session, None),
        data_source_provider=FakeDataSourceProvider(),
    )

    sources = service.list_data_sources()
    fields = service.list_source_fields("fake_source")

    assert sources[0].source_table == "fake_source"
    assert fields[0].source_field_name == "fake_source_id"


def test_static_provider_does_not_expose_dependency_health_check() -> None:
    assert not hasattr(StaticSampleProvider(), "health_check")
