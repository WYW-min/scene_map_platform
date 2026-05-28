from __future__ import annotations

from datetime import date

import pytest

from app.domains.business_codes import (
    ANNOTATION_BATCH_CODE_SPEC,
    ANNOTATION_TASK_CODE_SPEC,
    PROJECT_CODE_SPEC,
    SCENE_TERTIARY_CODE_SPEC,
    STANDARD_RULE_CODE_SPEC,
    format_business_code,
)


def test_format_project_business_code_uses_minimum_four_digit_sequence() -> None:
    code = format_business_code(
        spec=PROJECT_CODE_SPEC,
        business_date=date(2026, 5, 22),
        sequence_value=7,
    )

    assert code == "PRJ-20260522-0007"


def test_format_child_business_code_keeps_project_code_prefix() -> None:
    code = format_business_code(
        spec=STANDARD_RULE_CODE_SPEC,
        parent_code="PRJ-20260522-0007",
        business_date="20260522",
        sequence_value=12,
    )

    assert code == "PRJ-20260522-0007.RULE-20260522-0012"


def test_format_annotation_batch_code_uses_project_prefix() -> None:
    code = format_business_code(
        spec=ANNOTATION_BATCH_CODE_SPEC,
        parent_code="PRJ-20260522-0007",
        business_date="20260526",
        sequence_value=3,
    )

    assert code == "PRJ-20260522-0007.BATCH-20260526-0003"


def test_format_annotation_task_code_uses_batch_prefix() -> None:
    code = format_business_code(
        spec=ANNOTATION_TASK_CODE_SPEC,
        parent_code="PRJ-20260522-0007.BATCH-20260526-0003",
        business_date="20260527",
        sequence_value=9,
    )

    assert code == "PRJ-20260522-0007.BATCH-20260526-0003.TASK-20260527-0009"


def test_format_business_code_expands_sequence_without_truncation() -> None:
    code = format_business_code(
        spec=SCENE_TERTIARY_CODE_SPEC,
        parent_code="PRJ-20260522-0007",
        business_date="20260522",
        sequence_value=10000,
    )

    assert code.endswith("-10000")


def test_child_business_code_requires_parent_code() -> None:
    with pytest.raises(ValueError):
        format_business_code(
            spec=SCENE_TERTIARY_CODE_SPEC,
            business_date="20260522",
            sequence_value=1,
        )
