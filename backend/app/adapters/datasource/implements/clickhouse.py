from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol, Sequence

import clickhouse_connect
from clickhouse_connect.driver.exceptions import ClickHouseError

from app.adapters.datasource.base import (
    DataSourceHealthStatus,
    DataSourceProvider,
    DataSourceSample,
)
from app.adapters.interfaces import ExternalDependencyProvider
from app.adapters.datasource.normalizer import (
    metadata_text,
    normalize_clickhouse_type,
    normalize_connection_parts,
    split_source_identifier,
)
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.domains.standard_rules import BOOLEAN_VALUES, normalize_field_kind
from app.schemas.annotation import AnnotationConditionPayload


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
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PREDICTION_METHOD_FIELDS = ("recognition_type", "prediction_method", "pred_method")
_PREDICTED_LEVEL_2_FIELDS = ("pred_scene", "predicted_level_2", "prediction_level_2")
_PREDICTED_LEVEL_3_FIELDS = (
    "pred_usage",
    "predicted_level_3",
    "prediction_level_3",
    "prediction_result",
)
_SOURCE_ID_FIELDS = ("source_sample_id", "sample_id", "record_id", "log_id", "id", "uuid")


class ClickHouseQueryResult(Protocol):
    def named_results(self) -> Any: ...


class ClickHouseClient(Protocol):
    def query(
        self, query: str, parameters: dict[str, Any] | None = None
    ) -> ClickHouseQueryResult: ...

    def ping(self) -> bool: ...

    def close(self) -> None: ...


class ClickHouseProvider(DataSourceProvider, ExternalDependencyProvider):
    provider_name = "clickhouse"

    def __init__(
        self,
        *,
        connection_code: str = "ck_local",
        display_name: str = "",
        scheme: str | None = None,
        host: str,
        port: int = 8123,
        database: str,
        username: str | None = None,
        password: str | None = None,
        timeout: float | None = None,
        client: ClickHouseClient | None = None,
    ) -> None:
        if not str(host or "").strip():
            raise SceneMapError("CONFIG_ERROR", "ClickHouse 连接缺少 host", status_code=500)
        if not str(database or "").strip():
            raise SceneMapError(
                "CONFIG_ERROR", "ClickHouse 连接缺少 root/database", status_code=500
            )
        self.connection_code = connection_code
        self.display_name = display_name or connection_code
        self.scheme, self.host, self.port = normalize_connection_parts(
            host,
            scheme or "http",
            port,
        )
        self.database = database
        self.username = username or ""
        self.password = password or ""
        self.timeout = timeout or 5.0
        self.client = client
        self.log = logger.bind(
            component="datasource",
            provider=self.provider_name,
            connection_code=self.connection_code,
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
                "connection_code": self.connection_code,
                "source_name": row["name"],
                "source_identifier": row["name"],
                "description": metadata_text(row.get("comment")),
            }
            for row in rows
            if row.get("name")
        ]

    def list_fields(self, data_source: str) -> list[dict]:
        database, table = split_source_identifier(data_source, self.database)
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
            raise SceneMapError(
                "DATASOURCE_NOT_FOUND",
                "数据源不存在或无权限访问",
                status_code=404,
            )
        return [
            {
                "source_field_name": row["name"],
                "field_type": normalize_clickhouse_type(row.get("type", "")),
                "default_label": metadata_text(row.get("comment"), row["name"]),
            }
            for row in rows
            if row.get("name")
        ]

    def matching_sample_count(
        self,
        data_source: str,
        conditions: Sequence[AnnotationConditionPayload],
        *,
        limit: int,
    ) -> int:
        table_sql = self._source_table_sql(data_source)
        parameters: dict[str, Any] = {"limit_count": limit}
        where_sql = self._build_where_sql(conditions, parameters)
        rows = self._query_rows(
            f"""
            SELECT count() AS count
            FROM (
                SELECT 1
                FROM {table_sql}
                {where_sql}
                LIMIT %(limit_count)s
            )
            """,
            parameters=parameters,
            query_name="annotation_sample_count",
            log_extra={"source_table": data_source},
        )
        if not rows:
            return 0
        return int(rows[0].get("count") or 0)

    def matching_samples(
        self,
        data_source: str,
        conditions: Sequence[AnnotationConditionPayload],
        *,
        limit: int,
        fields: Sequence[str] | None = None,
    ) -> list[DataSourceSample]:
        table_sql = self._source_table_sql(data_source)
        select_fields = self._sample_select_fields(data_source, fields)
        select_sql = (
            ", ".join(_quote_identifier(field) for field in select_fields) if select_fields else "*"
        )
        candidate_limit = max(limit, limit * settings.annotation_sampling_candidate_multiplier)
        parameters: dict[str, Any] = {
            "limit_count": limit,
            "candidate_limit": candidate_limit,
        }
        where_sql = self._build_where_sql(conditions, parameters)
        rows = self._query_rows(
            f"""
            SELECT {select_sql}
            FROM (
                SELECT {select_sql}
                FROM {table_sql}
                {where_sql}
                LIMIT %(candidate_limit)s
            ) AS candidate_pool
            ORDER BY rand()
            LIMIT %(limit_count)s
            """,
            parameters=parameters,
            query_name="annotation_matching_samples",
            log_extra={"source_table": data_source},
        )
        return [self._to_sample(data_source, row, index) for index, row in enumerate(rows, start=1)]

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        start = time.perf_counter()
        client = self.client
        owns_client = client is None
        try:
            if client is None:
                client = self._create_client(timeout_seconds=timeout_seconds)
            healthy = client.ping()
            message = "ClickHouse 连接检查通过。" if healthy else "ClickHouse ping 返回失败。"
            status = "healthy" if healthy else "unhealthy"
            details: dict[str, str | int | float | bool] = {
                "connection_code": self.connection_code,
                "display_name": self.display_name,
                "database": self.database,
            }
        except (ClickHouseError, OSError, TimeoutError) as exc:
            status = "unhealthy"
            message = "ClickHouse 连接检查失败。"
            details = {
                "connection_code": self.connection_code,
                "display_name": self.display_name,
                "database": self.database,
                "error_type": type(exc).__name__,
            }
        finally:
            if owns_client and client is not None:
                client.close()

        return DataSourceHealthStatus(
            name=f"{self.adapter_type}.{self.connection_code}",
            provider=self.provider_name,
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
        bound_logger = self.log.bind(
            action="clickhouse_query", query=query_name, **(log_extra or {})
        )
        try:
            if client is None:
                client = self._create_client()
            result = client.query(sql, parameters=parameters)
            rows = list(result.named_results())
        except (ClickHouseError, OSError, TimeoutError) as exc:
            raise self._to_scene_map_error(exc, bound_logger) from exc
        except (AttributeError, TypeError, ValueError) as exc:
            bound_logger.bind(
                result="exception",
                duration_ms=round((time.perf_counter() - start) * 1000, 2),
                exception_type=type(exc).__name__,
            ).exception("ClickHouse 查询返回格式异常")
            raise SceneMapError(
                "DATASOURCE_ERROR",
                "ClickHouse 返回数据格式不正确",
                status_code=502,
            )
        finally:
            if owns_client and client is not None:
                client.close()

        bound_logger.bind(
            result="success",
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
            row_count=len(rows),
        ).debug("ClickHouse 查询完成")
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

    def _source_table_sql(self, data_source: str) -> str:
        database, table = split_source_identifier(data_source, self.database)
        return f"{_quote_identifier(database)}.{_quote_identifier(table)}"

    def _sample_select_fields(self, data_source: str, fields: Sequence[str] | None) -> list[str]:
        if not fields:
            return []
        available_fields = {item["source_field_name"] for item in self.list_fields(data_source)}
        requested: list[str] = []
        for field in [
            *fields,
            *_SOURCE_ID_FIELDS,
            *_PREDICTION_METHOD_FIELDS,
            *_PREDICTED_LEVEL_2_FIELDS,
            *_PREDICTED_LEVEL_3_FIELDS,
        ]:
            if field in available_fields and field not in requested:
                requested.append(field)
        return requested

    def _build_where_sql(
        self,
        conditions: Sequence[AnnotationConditionPayload],
        parameters: dict[str, Any],
    ) -> str:
        if not conditions:
            return ""
        groups: list[list[str]] = [[]]
        for index, condition in enumerate(
            sorted(conditions, key=lambda item: item.sort_order or 0),
            start=1,
        ):
            groups[-1].append(self._condition_sql(condition, parameters, index))
            if condition.logic_relation == "or":
                groups.append([])
        group_sql = ["(" + " AND ".join(group) + ")" for group in groups if group]
        return "WHERE " + " OR ".join(group_sql) if group_sql else ""

    def _condition_sql(
        self,
        condition: AnnotationConditionPayload,
        parameters: dict[str, Any],
        index: int,
    ) -> str:
        field_sql = _quote_identifier(condition.source_field_name)
        operator = condition.operator.strip()
        kind = normalize_field_kind(condition.field_type)
        if operator == "为空":
            if kind == "text":
                return f"(isNull({field_sql}) OR ifNull(toString({field_sql}), '') = '')"
            return f"isNull({field_sql})"
        if operator == "不为空":
            if kind == "text":
                return f"(NOT isNull({field_sql}) AND ifNull(toString({field_sql}), '') != '')"
            return f"NOT isNull({field_sql})"
        if operator == "包含":
            param = f"condition_{index}_value"
            parameters[param] = condition.filter_value
            return f"positionUTF8(ifNull(toString({field_sql}), ''), %({param})s) > 0"
        if operator == "不包含":
            param = f"condition_{index}_value"
            parameters[param] = condition.filter_value
            return f"positionUTF8(ifNull(toString({field_sql}), ''), %({param})s) = 0"
        if operator in {"介于", "不介于"}:
            start_param = f"condition_{index}_start"
            end_param = f"condition_{index}_end"
            parameters[start_param] = _condition_parameter(kind, condition.filter_value)
            parameters[end_param] = _condition_parameter(kind, condition.filter_value_end)
            between_sql = f"({field_sql} BETWEEN %({start_param})s AND %({end_param})s)"
            return f"NOT {between_sql}" if operator == "不介于" else between_sql
        sql_operator = {
            "等于": "=",
            "不等于": "!=",
            "大于": ">",
            "大于等于": ">=",
            "小于": "<",
            "小于等于": "<=",
        }.get(operator)
        if not sql_operator:
            raise SceneMapError("INVALID_PARAM", "操作符与字段类型不匹配")
        param = f"condition_{index}_value"
        parameters[param] = _condition_parameter(kind, condition.filter_value)
        return f"{field_sql} {sql_operator} %({param})s"

    def _to_sample(self, data_source: str, row: dict[str, Any], index: int) -> DataSourceSample:
        values = {key: _jsonable(value) for key, value in row.items()}
        return DataSourceSample(
            source_sample_id=_source_sample_id(data_source, values, index),
            values=values,
            prediction_method=_first_text(values, _PREDICTION_METHOD_FIELDS),
            predicted_level_2=_first_text(values, _PREDICTED_LEVEL_2_FIELDS),
            predicted_level_3=_first_text(values, _PREDICTED_LEVEL_3_FIELDS),
        )

    def _to_scene_map_error(self, exc: BaseException, bound_logger) -> SceneMapError:
        message = str(exc).lower()
        error_type = type(exc).__name__
        bound_logger.bind(
            result="failed",
            error_type=error_type,
        ).warning("ClickHouse 查询失败")
        if "timeout" in message or "timed out" in message:
            return SceneMapError(
                "DATASOURCE_TIMEOUT",
                "ClickHouse 查询超时，请稍后重试",
                status_code=502,
            )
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


def _quote_identifier(value: str) -> str:
    clean = value.strip().strip("`")
    if not _IDENTIFIER_PATTERN.match(clean):
        raise SceneMapError("INVALID_PARAM", "ClickHouse 标识符格式不正确")
    return f"`{clean}`"


def _condition_parameter(kind: str, value: str) -> Any:
    clean = value.strip()
    if kind == "numeric":
        try:
            return Decimal(clean)
        except InvalidOperation as exc:
            raise SceneMapError(
                "INVALID_PARAM",
                "数字字段比较值必须为有限数字",
            ) from exc
    if kind == "boolean":
        normalized = BOOLEAN_VALUES.get(clean.lower())
        if normalized is None:
            raise SceneMapError("INVALID_PARAM", "布尔字段只能选择 是 或 否")
        return normalized == "true"
    return clean


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date | datetime):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _first_text(values: dict[str, Any], fields: Sequence[str]) -> str:
    for field in fields:
        value = values.get(field)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _source_sample_id(data_source: str, values: dict[str, Any], index: int) -> str:
    for field in _SOURCE_ID_FIELDS:
        value = values.get(field)
        if value is not None and str(value).strip():
            return f"{str(value).strip()[:96]}-{index}"
    payload = json.dumps(values, ensure_ascii=False, sort_keys=True, default=str)
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:20]
    source = data_source.split(".")[-1][:48]
    return f"{source}-{digest}-{index}"
