from __future__ import annotations

from dataclasses import dataclass

from app.domains.condition_matching import matches_condition_values


@dataclass
class Condition:
    source_field_name: str
    field_type: str
    operator: str
    filter_value: str
    filter_value_end: str = ""
    logic_relation: str = "and"
    sort_order: int = 1


def test_matches_date_between_condition() -> None:
    assert matches_condition_values(
        {"created_at": "2026-05-26"},
        [Condition("created_at", "date", "介于", "2026-05-01", "2026-05-31")],
    )


def test_matches_date_single_value_comparison_condition() -> None:
    assert matches_condition_values(
        {"created_at": "2026-05-26"},
        [Condition("created_at", "date", "大于等于", "2026-05-26")],
    )

    assert matches_condition_values(
        {"created_at": "2026-05-26"},
        [Condition("created_at", "date", "等于", "2026-05-26")],
    )


def test_matches_decimal_not_between_condition() -> None:
    assert matches_condition_values(
        {"amount": "120.5"},
        [Condition("amount", "decimal", "不介于", "1", "100")],
    )


def test_matches_decimal_single_value_comparison_condition() -> None:
    assert matches_condition_values(
        {"amount": "120.5"},
        [Condition("amount", "decimal", "等于", "120.5")],
    )

    assert matches_condition_values(
        {"amount": "120.5"},
        [Condition("amount", "decimal", "不等于", "100")],
    )


def test_matches_bool_condition_with_business_label() -> None:
    assert matches_condition_values(
        {"enabled": "是"},
        [Condition("enabled", "bool", "等于", "true")],
    )


def test_matches_string_empty_condition_with_null_or_empty_string() -> None:
    condition = [Condition("industry_name", "string", "为空", "")]

    assert matches_condition_values({"industry_name": ""}, condition)
    assert matches_condition_values({"industry_name": None}, condition)
    assert not matches_condition_values({"industry_name": "0"}, condition)


def test_matches_not_empty_condition_for_every_field_kind() -> None:
    assert matches_condition_values(
        {"industry_name": "物流"}, [Condition("industry_name", "string", "不为空", "")]
    )
    assert not matches_condition_values(
        {"industry_name": ""}, [Condition("industry_name", "string", "不为空", "")]
    )
    assert not matches_condition_values(
        {"industry_name": None}, [Condition("industry_name", "string", "不为空", "")]
    )
    assert matches_condition_values({"amount": "0"}, [Condition("amount", "decimal", "不为空", "")])
    assert matches_condition_values({"enabled": "否"}, [Condition("enabled", "bool", "不为空", "")])


def test_matches_conditions_use_and_precedence_over_or() -> None:
    assert matches_condition_values(
        {"status": "pass", "amount": "1", "created_at": "2026-01-01"},
        [
            Condition("status", "string", "等于", "pass", logic_relation="or", sort_order=1),
            Condition("amount", "decimal", "大于", "10", logic_relation="and", sort_order=2),
            Condition("created_at", "date", "大于", "2026-05-01", logic_relation="", sort_order=3),
        ],
    )
