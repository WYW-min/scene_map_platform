from __future__ import annotations

from enum import StrEnum


class SceneCategoryArea(StrEnum):
    MAINLAND_CHINA = "中国大陆"
    NON_MAINLAND_CHINA = "中国非大陆"
    OVERSEAS = "海外"


AREA_VALUES = tuple(area.value for area in SceneCategoryArea)


def normalize_name(value: str) -> str:
    return value.strip().casefold()


def split_keywords(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item.strip() for item in value if item.strip()]
    normalized = value.replace("，", ",").replace("；", ",").replace(";", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


def join_keywords(value: str | list[str] | None) -> str:
    return ";".join(split_keywords(value))
