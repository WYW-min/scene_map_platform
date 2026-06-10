from __future__ import annotations

import os

import pytest

from app.adapters.datasource import get_data_source_provider


pytestmark = pytest.mark.skipif(
    os.getenv("SCENE_MAP_RUN_EXTERNAL_TESTS") != "1",
    reason="external ClickHouse tests are opt-in",
)


def test_clickhouse_lists_real_data_sources_and_fields() -> None:
    provider = get_data_source_provider()

    health = provider.health_check()
    sources = provider.list_data_sources()

    assert health.healthy
    if not sources:
        pytest.skip("configured ClickHouse database has no visible tables")
    first_source = sources[0]["source_identifier"]
    fields = provider.list_fields(first_source)

    assert first_source
    assert fields
    assert {"source_field_name", "field_type", "default_label"} <= set(fields[0])
