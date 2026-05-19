from __future__ import annotations

import pytest

from app.core.exceptions import SceneMapError
from app.domains.standard_rules import (
    build_logic_expression,
    operators_for_field_type,
    validate_compare_value,
)


def test_build_logic_expression_formats_and_precedence() -> None:
    expression = build_logic_expression(
        [
            {
                "sort_order": 1,
                "field_label": "字段A",
                "operator": "等于",
                "compare_value": "a",
                "logic_relation": "and",
            },
            {
                "sort_order": 2,
                "field_label": "字段B",
                "operator": "包含",
                "compare_value": "b",
                "logic_relation": "or",
            },
            {
                "sort_order": 3,
                "field_label": "字段C",
                "operator": "为空",
                "compare_value": "",
                "logic_relation": "",
            },
        ]
    )

    assert expression == "(字段A 等于 a 且 字段B 包含 b) 或 字段C 为空"


def test_build_logic_expression_keeps_simple_and_chain_readable() -> None:
    expression = build_logic_expression(
        [
            {
                "sort_order": 1,
                "field_label": "字段A",
                "operator": "大于",
                "compare_value": "1",
                "logic_relation": "and",
            },
            {
                "sort_order": 2,
                "field_label": "字段B",
                "operator": "小于",
                "compare_value": "9",
                "logic_relation": "",
            },
        ]
    )

    assert expression == "字段A 大于 1 且 字段B 小于 9"


def test_operator_options_follow_field_type() -> None:
    assert operators_for_field_type("string") == ("包含", "不包含", "为空", "等于", "不等于")
    assert operators_for_field_type("Int64") == ("介于", "不介于", "大于", "大于等于", "小于", "小于等于")
    assert operators_for_field_type("DateTime") == ("介于",)


def test_datetime_compare_value_requires_between_range() -> None:
    assert validate_compare_value(
        field_type="DateTime",
        operator="介于",
        compare_value="2026-05-01 00:00:00",
        compare_value_end="2026-05-02 00:00:00",
    ) == ("2026-05-01 00:00:00", "2026-05-02 00:00:00")

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="DateTime",
            operator="等于",
            compare_value="2026-05-01",
        )

    assert exc.value.code == "INVALID_PARAM"
