from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import uuid4

from app.domains.enums import ProjectStatus


class DataSourceType(StrEnum):
    CLICKHOUSE = "clickhouse"
    STATIC = "static"


def make_project_code(project_id: int | None = None) -> str:
    suffix = f"{project_id:06d}" if project_id is not None else uuid4().hex[:10].upper()
    return f"PRJ-{datetime.now().strftime('%Y%m%d')}-{suffix}"


def make_result_code() -> str:
    return f"result_{uuid4().hex}"


__all__ = ["DataSourceType", "ProjectStatus", "make_project_code", "make_result_code"]
