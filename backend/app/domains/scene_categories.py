from __future__ import annotations

from app.domains.enums import SCENE_CATEGORY_AREA_OPTIONS, SceneCategoryArea


AREA_VALUES = tuple(item.value for item in SCENE_CATEGORY_AREA_OPTIONS)
CATEGORY_NAME_MAX_LENGTH = 80
CATEGORY_DEFINITION_MAX_LENGTH = 500
CATEGORY_KEYWORDS_MAX_LENGTH = 500
CATEGORY_REMARK_MAX_LENGTH = 500
SCENE_CATEGORY_IMPORT_MAX_ROWS = 2000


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


__all__ = [
    "AREA_VALUES",
    "CATEGORY_DEFINITION_MAX_LENGTH",
    "CATEGORY_KEYWORDS_MAX_LENGTH",
    "CATEGORY_NAME_MAX_LENGTH",
    "CATEGORY_REMARK_MAX_LENGTH",
    "SCENE_CATEGORY_IMPORT_MAX_ROWS",
    "SceneCategoryArea",
    "join_keywords",
    "normalize_name",
    "split_keywords",
]
