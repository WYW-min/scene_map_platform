from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from app.core.exceptions import SceneMapError

_WRAPPED_TYPE_PATTERN = re.compile(r"^(?:nullable|lowcardinality)\((.*)\)$", re.IGNORECASE)


def normalize_clickhouse_type(raw_type: str) -> str:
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


def split_source_identifier(source_identifier: str, default_database: str) -> tuple[str, str]:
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


def normalize_connection_parts(host: str, scheme: str, port: int) -> tuple[str, str, int]:
    parsed = urlparse(host)
    if parsed.scheme in {"http", "https"}:
        return parsed.scheme, parsed.hostname or host, parsed.port or port
    return scheme, host.rstrip("/"), port


def metadata_text(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    return text or fallback
