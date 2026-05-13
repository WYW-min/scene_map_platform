from __future__ import annotations

import pytest
from clickhouse_connect.driver.exceptions import OperationalError

from app.adapters.datasource import ClickHouseProvider
from app.core.exceptions import SceneMapError


class FakeQueryResult:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows

    def named_results(self):
        return iter(self.rows)


class FakeClickHouseClient:
    def __init__(
        self,
        responses: dict[str, list[dict] | BaseException],
        *,
        ping_result: bool | BaseException = True,
    ) -> None:
        self.responses = responses
        self.ping_result = ping_result
        self.queries: list[tuple[str, dict]] = []
        self.closed = False

    def query(self, query: str, parameters: dict | None = None) -> FakeQueryResult:
        params = parameters or {}
        self.queries.append((query, params))
        if "FROM system.tables" in query:
            response = self.responses["tables"]
        elif "FROM system.columns" in query:
            response = self.responses["columns"]
        else:
            raise AssertionError(f"unexpected query: {query}")
        if isinstance(response, BaseException):
            raise response
        return FakeQueryResult(response)

    def ping(self) -> bool:
        if isinstance(self.ping_result, BaseException):
            raise self.ping_result
        return self.ping_result

    def close(self) -> None:
        self.closed = True


def _provider(client: FakeClickHouseClient) -> ClickHouseProvider:
    return ClickHouseProvider(
        host="clickhouse.test",
        port=8123,
        database="scene_map_source",
        username="tester",
        password="secret",
        client=client,
    )


def test_clickhouse_provider_lists_tables_and_fields() -> None:
    client = FakeClickHouseClient(
        {
            "tables": [
                {
                    "name": "ods_print_records",
                    "engine": "MergeTree",
                    "comment": "ODS 打印记录明细",
                }
            ],
            "columns": [
                {"name": "device_id", "type": "Nullable(String)", "comment": "设备 ID"},
                {"name": "print_count", "type": "UInt64", "comment": "打印张数"},
                {"name": "created_at", "type": "DateTime", "comment": ""},
            ],
        }
    )
    provider = _provider(client)

    sources = provider.list_data_sources()
    fields = provider.list_fields("ods_print_records")

    assert sources == [
        {
            "source_type": "clickhouse",
            "source_name": "ods_print_records",
            "source_table": "ods_print_records",
            "description": "ODS 打印记录明细",
        }
    ]
    assert fields == [
        {"source_field_name": "device_id", "field_type": "string", "default_label": "设备 ID"},
        {"source_field_name": "print_count", "field_type": "int", "default_label": "打印张数"},
        {"source_field_name": "created_at", "field_type": "datetime", "default_label": "created_at"},
    ]
    assert "comment" in client.queries[0][0]
    assert "comment" in client.queries[1][0]
    assert client.queries[0][1] == {"database": "scene_map_source"}
    assert client.queries[1][1] == {"database": "scene_map_source", "table": "ods_print_records"}


def test_clickhouse_provider_uses_explicit_database_from_source_identifier() -> None:
    client = FakeClickHouseClient({"tables": [], "columns": [{"name": "field_a", "type": "String"}]})
    provider = _provider(client)

    provider.list_fields("other_db.table_a")

    assert client.queries[0][1] == {"database": "other_db", "table": "table_a"}


def test_clickhouse_provider_raises_stable_error_for_missing_table() -> None:
    provider = _provider(FakeClickHouseClient({"tables": [], "columns": []}))

    with pytest.raises(SceneMapError) as exc_info:
        provider.list_fields("missing_table")

    assert exc_info.value.code == "DATASOURCE_NOT_FOUND"
    assert exc_info.value.status_code == 404


def test_clickhouse_provider_hides_driver_errors_behind_business_error() -> None:
    provider = _provider(
        FakeClickHouseClient(
            {
                "tables": OperationalError("raw clickhouse error with internal detail"),
                "columns": [],
            }
        )
    )

    with pytest.raises(SceneMapError) as exc_info:
        provider.list_data_sources()

    assert exc_info.value.code == "DATASOURCE_ERROR"
    assert "raw clickhouse error" not in exc_info.value.message


def test_clickhouse_provider_health_check_reports_ping_result() -> None:
    provider = _provider(FakeClickHouseClient({"tables": [], "columns": []}, ping_result=True))

    result = provider.health_check(timeout_seconds=1)

    assert result.healthy
    assert result.provider == "clickhouse"
    assert result.details["database"] == "scene_map_source"


def test_clickhouse_provider_health_check_converts_errors_to_unhealthy() -> None:
    provider = _provider(
        FakeClickHouseClient(
            {"tables": [], "columns": []},
            ping_result=OperationalError("raw clickhouse error with internal detail"),
        )
    )

    result = provider.health_check(timeout_seconds=1)

    assert not result.healthy
    assert result.message == "ClickHouse ping failed."
    assert result.details["error_type"] == "OperationalError"
