from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class BusinessCodeScope(StrEnum):
    PROJECT = "project"
    SCENE_CATEGORY_PRIMARY = "scene_category_primary"
    SCENE_CATEGORY_SECONDARY = "scene_category_secondary"
    SCENE_CATEGORY_TERTIARY = "scene_category_tertiary"
    STANDARD_RULE = "standard_rule"
    ANNOTATION_BATCH = "annotation_batch"
    ANNOTATION_TASK = "annotation_task"


@dataclass(frozen=True)
class BusinessCodeSpec:
    scope: BusinessCodeScope
    prefix: str
    parent_required: bool = False


PROJECT_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.PROJECT, "PRJ")
SCENE_PRIMARY_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.SCENE_CATEGORY_PRIMARY, "SCN1", True)
SCENE_SECONDARY_CODE_SPEC = BusinessCodeSpec(
    BusinessCodeScope.SCENE_CATEGORY_SECONDARY, "SCN2", True
)
SCENE_TERTIARY_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.SCENE_CATEGORY_TERTIARY, "SCN3", True)
STANDARD_RULE_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.STANDARD_RULE, "RULE", True)
ANNOTATION_BATCH_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.ANNOTATION_BATCH, "BATCH", True)
ANNOTATION_TASK_CODE_SPEC = BusinessCodeSpec(BusinessCodeScope.ANNOTATION_TASK, "TASK", True)

MIN_SEQUENCE_WIDTH = 4


def business_date_value(value: date | datetime | None = None) -> str:
    if value is None:
        value = datetime.now()
    return value.strftime("%Y%m%d")


def format_business_code(
    *,
    spec: BusinessCodeSpec,
    sequence_value: int,
    business_date: date | datetime | str | None = None,
    parent_code: str = "",
) -> str:
    if sequence_value < 1:
        raise ValueError("sequence_value must be positive")
    clean_parent = parent_code.strip()
    if spec.parent_required and not clean_parent:
        raise ValueError(f"{spec.scope.value} business code requires parent_code")
    if isinstance(business_date, str):
        date_text = business_date
    else:
        date_text = business_date_value(business_date)
    sequence_text = str(sequence_value).zfill(MIN_SEQUENCE_WIDTH)
    code = f"{spec.prefix}-{date_text}-{sequence_text}"
    if clean_parent:
        return f"{clean_parent}.{code}"
    return code


__all__ = [
    "BusinessCodeScope",
    "BusinessCodeSpec",
    "ANNOTATION_BATCH_CODE_SPEC",
    "ANNOTATION_TASK_CODE_SPEC",
    "PROJECT_CODE_SPEC",
    "SCENE_PRIMARY_CODE_SPEC",
    "SCENE_SECONDARY_CODE_SPEC",
    "SCENE_TERTIARY_CODE_SPEC",
    "STANDARD_RULE_CODE_SPEC",
    "business_date_value",
    "format_business_code",
]
