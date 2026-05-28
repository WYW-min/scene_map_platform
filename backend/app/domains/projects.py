from __future__ import annotations

import re
from enum import StrEnum
from uuid import uuid4

from app.domains.enums import ProjectStatus

FIELD_TYPE_SUFFIX_PATTERN = re.compile(
    r"\s*[（(]\s*"
    r"(?:string|str|int|integer|bigint|smallint|tinyint|uint\d*|int\d*|float|double|"
    r"decimal(?:\s*\(\s*\d+\s*,\s*\d+\s*\))?|numeric|number|date|datetime|timestamp|bool|boolean)"
    r"\s*[）)]\s*$",
    re.IGNORECASE,
)


class DataSourceType(StrEnum):
    CLICKHOUSE = "clickhouse"
    STATIC = "static"


def make_result_code() -> str:
    return f"result_{uuid4().hex}"


def clean_field_display_name(value: str | None, fallback: str = "") -> str:
    clean = FIELD_TYPE_SUFFIX_PATTERN.sub("", (value or "").strip()).strip()
    return clean or fallback.strip()


__all__ = ["DataSourceType", "ProjectStatus", "clean_field_display_name", "make_result_code"]
