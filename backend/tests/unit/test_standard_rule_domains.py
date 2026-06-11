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


def test_build_logic_expression_displays_boolean_value_as_business_label() -> None:
    expression = build_logic_expression(
        [
            {
                "sort_order": 1,
                "field_type": "Bool",
                "field_label": "是否有效",
                "operator": "等于",
                "compare_value": "true",
                "logic_relation": "",
            },
        ]
    )

    assert expression == "是否有效 等于 是"


def test_operator_options_follow_field_type() -> None:
    comparable_operators = (
        "等于",
        "不等于",
        "大于",
        "大于等于",
        "小于",
        "小于等于",
        "介于",
        "不介于",
        "为空",
        "不为空",
    )
    assert operators_for_field_type("string") == (
        "包含",
        "不包含",
        "等于",
        "不等于",
        "为空",
        "不为空",
    )
    assert operators_for_field_type("Int64") == comparable_operators
    assert operators_for_field_type("DateTime") == comparable_operators
    assert operators_for_field_type("Bool") == ("等于", "不等于", "为空", "不为空")
    assert operators_for_field_type("Nullable(Boolean)") == ("等于", "不等于", "为空", "不为空")


def test_datetime_compare_value_supports_single_value_and_between_range() -> None:
    assert validate_compare_value(
        field_type="DateTime",
        operator="等于",
        compare_value="2026-05-01",
    ) == ("2026-05-01", "")

    assert validate_compare_value(
        field_type="DateTime",
        operator="大于",
        compare_value="2026-05-01 00:00:00",
    ) == ("2026-05-01 00:00:00", "")

    assert validate_compare_value(
        field_type="DateTime",
        operator="介于",
        compare_value="2026-05-01 00:00:00",
        compare_value_end="2026-05-02 00:00:00",
    ) == ("2026-05-01 00:00:00", "2026-05-02 00:00:00")

    assert validate_compare_value(field_type="DateTime", operator="为空", compare_value="") == (
        "",
        "",
    )
    assert validate_compare_value(field_type="DateTime", operator="不为空", compare_value="") == (
        "",
        "",
    )


def test_datetime_compare_value_rejects_slash_date_format() -> None:
    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="DateTime",
            operator="介于",
            compare_value="2026/05/01",
            compare_value_end="2026/05/02",
        )

    assert exc.value.code == "INVALID_PARAM"


def test_numeric_compare_value_uses_finite_decimal_and_validates_range_order() -> None:
    assert validate_compare_value(
        field_type="Decimal(10,2)",
        operator="等于",
        compare_value="10.50",
    ) == ("10.50", "")

    assert validate_compare_value(field_type="Float64", operator="为空", compare_value="") == (
        "",
        "",
    )
    assert validate_compare_value(field_type="Float64", operator="不为空", compare_value="") == (
        "",
        "",
    )

    assert validate_compare_value(
        field_type="Decimal(10,2)",
        operator="介于",
        compare_value="-1.5",
        compare_value_end="0",
    ) == ("-1.5", "0")

    for invalid in ("NaN", "Infinity", "1,000", "中文"):
        with pytest.raises(SceneMapError) as exc:
            validate_compare_value(field_type="Float64", operator="大于", compare_value=invalid)
        assert exc.value.message == "数字字段比较值必须为有限数字"

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="Int64",
            operator="介于",
            compare_value="9",
            compare_value_end="1",
        )
    assert exc.value.message == "数值区间下限不能大于上限"


def test_datetime_compare_value_validates_strict_format_and_range_order() -> None:
    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="DateTime",
            operator="介于",
            compare_value="2026-05-02",
            compare_value_end="2026-05-01",
        )
    assert exc.value.message == "日期时间区间开始时间不能晚于结束时间"

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="DateTime",
            operator="介于",
            compare_value="2026-05-01T00:00:00",
            compare_value_end="2026-05-02T00:00:00",
        )
    assert exc.value.message == "日期时间字段比较值格式不正确"


def test_boolean_compare_value_normalizes_supported_literals() -> None:
    assert validate_compare_value(field_type="Bool", operator="等于", compare_value="是") == (
        "true",
        "",
    )
    assert validate_compare_value(field_type="Bool", operator="等于", compare_value="false") == (
        "false",
        "",
    )
    assert validate_compare_value(field_type="Bool", operator="不等于", compare_value="0") == (
        "false",
        "",
    )

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(field_type="Bool", operator="等于", compare_value="可能")
    assert exc.value.message == "布尔字段只能选择 是 或 否"


def test_non_between_and_empty_operator_reject_invalid_operands() -> None:
    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(
            field_type="string",
            operator="包含",
            compare_value="物流",
            compare_value_end="订单",
        )
    assert exc.value.message == "非区间类操作符不允许填写结束值"

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(field_type="string", operator="", compare_value="物流")
    assert exc.value.message == "请选择操作符"

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(field_type="string", operator="为空", compare_value="物流")
    assert exc.value.message == "为空操作符不允许填写比较值"

    with pytest.raises(SceneMapError) as exc:
        validate_compare_value(field_type="string", operator="不为空", compare_value="物流")
    assert exc.value.message == "不为空操作符不允许填写比较值"
