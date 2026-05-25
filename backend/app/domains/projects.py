from __future__ import annotations

from enum import StrEnum
from uuid import uuid4

from app.domains.enums import ProjectStatus


class DataSourceType(StrEnum):
    CLICKHOUSE = "clickhouse"
    STATIC = "static"


def make_result_code() -> str:
    return f"result_{uuid4().hex}"


__all__ = ["DataSourceType", "ProjectStatus", "make_result_code"]
