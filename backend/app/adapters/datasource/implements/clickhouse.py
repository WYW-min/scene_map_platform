from __future__ import annotations

import re
import time
from typing import Any, Protocol
from urllib.parse import urlparse

import clickhouse_connect
from clickhouse_connect.driver.exceptions import ClickHouseError

from app.adapters.datasource.base import DataSourceHealthStatus
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.logging import logger


_WRAPPED_TYPE_PATTERN = re.compile(r"^(?:nullable|lowcardinality)\((.*)\)$", re.IGNORECASE)
_FORBIDDEN_MARKERS = (
    "401",
    "403",
    "access denied",
    "authentication failed",
    "code: 497",
    "code: 516",
    "forbidden",
    "not enough privileges",
    "unauthorized",
)


class ClickHouseQueryResult(Protocol):
    def named_results(self) -> Any:
        ...


class ClickHouseClient(Protocol):
    def query(self, query: str, parameters: dict[str, Any] | None = None) -> ClickHouseQueryResult:
        ...

    def ping(self) -> bool:
        ...

    def close(self) -> None:
        ...


def _normalize_clickhouse_type(raw_type: str) -> str:
    value = raw_type.strip()
    while match := _WRAPPED_TYPE_PATTERN.match(value):
        value = match.group(1).strip()

    lowered = value.lower()
    if lowered.startswith(("string", "fixedstring", "uuid", "enum", "ipv4", "ipv6")):
        return "string"
    if lowered.startswith("datetime"):
        return "datetime"
    if lowered.startswith("date"):
        return "date"
    if lowered.startswith("decimal"):
        return "decimal"
    if lowered.startswith(("int", "uint")):
        return "int"
    if lowered.startswith("float"):
        return "float"
    if lowered.startswith("bool"):
        return "bool"
    if lowered.startswith("array"):
        return "array"
    return "string"


def _split_source_identifier(source_identifier: str, default_database: str) -> tuple[str, str]:
    value = source_identifier.strip()
    if not value:
        raise SceneMapError("INVALID_PARAM", "数据源标识不能为空")
    if "." in value:
        database, table = value.split(".", 1)
        database = database.strip().strip("`")
        table = table.strip().strip("`")
    else:
        database = default_database
        table = value.strip("`")
    if not database or not table:
        raise SceneMapError("INVALID_PARAM", "数据源标识格式不正确")
    return database, table


def _normalize_connection_parts(host: str, scheme: str, port: int) -> tuple[str, str, int]:
    parsed = urlparse(host)
    if parsed.scheme in {"http", "https"}:
        return parsed.scheme, parsed.hostname or host, parsed.port or port
    return scheme, host.rstrip("/"), port


def _metadata_text(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text or fallback


class ClickHouseProvider:
    def __init__(
        self,
        *,
        scheme: str | None = None,
        host: str | None = None,
        port: int | None = None,
        database: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: float | None = None,
        client: ClickHouseClient | None = None,
    ) -> None:
        self.scheme, self.host, self.port = _normalize_connection_parts(
            host or settings.clickhouse_host,
            scheme or settings.clickhouse_scheme,
            port or settings.clickhouse_port,
        )
        self.database = database or settings.clickhouse_database
        self.username = username if username is not None else settings.scene_map_clickhouse_user
        self.password = password if password is not None else settings.scene_map_clickhouse_password
        self.timeout = timeout or settings.clickhouse_timeout_seconds
        self.client = client
        self.log = logger.bind(
            component="clickhouse",
            host=self.host,
            port=self.port,
            database=self.database,
        )

    def list_data_sources(self) -> list[dict]:
        rows = self._query_rows(
            """
            SELECT name, engine, comment
            FROM system.tables
            WHERE database = %(database)s
            ORDER BY name
            """,
            parameters={"database": self.database},
            query_name="list_data_sources",
        )
        return [
            {
                "source_type": "clickhouse",
                "source_name": row["name"],
                "source_table": row["name"],
                "description": _metadata_text(row.get("comment")),
            }
            for row in rows
            if row.get("name")
        ]

    def list_fields(self, data_source: str) -> list[dict]:
        database, table = _split_source_identifier(data_source, self.database)
        rows = self._query_rows(
            """
            SELECT name, type, comment
            FROM system.columns
            WHERE database = %(database)s
              AND table = %(table)s
            ORDER BY position
            """,
            parameters={"database": database, "table": table},
            query_name="list_fields",
            log_extra={"source_database": database, "source_table": table},
        )
        if not rows:
            raise SceneMapError("DATASOURCE_NOT_FOUND", "数据源不存在或无权限访问", status_code=404)
        return [
            {
                "source_field_name": row["name"],
                "field_type": _normalize_clickhouse_type(row.get("type", "")),
                "default_label": _metadata_text(row.get("comment"), row["name"]),
            }
            for row in rows
            if row.get("name")
        ]

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        start = time.perf_counter()
        client = self.client
        owns_client = client is None
        try:
            if client is None:
                client = self._create_client(timeout_seconds=timeout_seconds)
            healthy = client.ping()
            message = "ClickHouse ping succeeded." if healthy else "ClickHouse ping returned false."
            status = "healthy" if healthy else "unhealthy"
            details: dict[str, str | int | float | bool] = {"database": self.database}
        except (ClickHouseError, OSError, TimeoutError) as exc:
            status = "unhealthy"
            message = "ClickHouse ping failed."
            details = {"database": self.database, "error_type": type(exc).__name__}
        finally:
            if owns_client and client is not None:
                client.close()

        return DataSourceHealthStatus(
            provider="clickhouse",
            status=status,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            message=message,
            details=details,
        )

    def _query_rows(
        self,
        sql: str,
        *,
        parameters: dict[str, Any],
        query_name: str,
        log_extra: dict[str, Any] | None = None,
    ) -> list[dict]:
        start = time.perf_counter()
        client = self.client
        owns_client = client is None
        bound_logger = self.log.bind(query=query_name, **(log_extra or {}))
        try:
            if client is None:
                client = self._create_client()
            result = client.query(sql, parameters=parameters)
            rows = list(result.named_results())
        except (ClickHouseError, OSError, TimeoutError) as exc:
            raise self._to_scene_map_error(exc, bound_logger) from exc
        except (AttributeError, TypeError, ValueError) as exc:
            bound_logger.bind(error_type=type(exc).__name__).exception(
                "clickhouse metadata query returned invalid result"
            )
            raise SceneMapError("DATASOURCE_ERROR", "ClickHouse 返回数据格式不正确", status_code=502)
        finally:
            if owns_client and client is not None:
                client.close()

        bound_logger.bind(
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            row_count=len(rows),
        ).debug("clickhouse metadata query succeeded")
        return rows

    def _create_client(self, timeout_seconds: float | None = None) -> ClickHouseClient:
        timeout = timeout_seconds or self.timeout
        return clickhouse_connect.get_client(
            host=self.host,
            port=self.port,
            username=self.username or None,
            password=self.password or "",
            database=self.database,
            interface=self.scheme,
            secure=self.scheme == "https",
            connect_timeout=timeout,
            send_receive_timeout=timeout,
            client_name="scene_map_platform",
        )

    def _to_scene_map_error(self, exc: BaseException, bound_logger) -> SceneMapError:
        message = str(exc).lower()
        error_type = type(exc).__name__
        bound_logger.bind(error_type=error_type).warning("clickhouse metadata query failed")
        if "timeout" in message or "timed out" in message:
            return SceneMapError("DATASOURCE_TIMEOUT", "ClickHouse 查询超时，请稍后重试", status_code=502)
        if any(marker in message for marker in _FORBIDDEN_MARKERS):
            return SceneMapError(
                "DATASOURCE_FORBIDDEN",
                "ClickHouse 账号无权限访问当前数据源",
                status_code=502,
            )
        return SceneMapError(
            "DATASOURCE_ERROR",
            "ClickHouse 数据源访问失败，请检查连接配置或服务状态",
            status_code=502,
        )
