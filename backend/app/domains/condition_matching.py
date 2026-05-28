from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol, Sequence

from app.domains.standard_rules import BOOLEAN_VALUES, normalize_field_kind


class FieldCondition(Protocol):
    source_field_name: str
    field_type: str
    operator: str
    filter_value: str
    filter_value_end: str | None
    logic_relation: str | None
    sort_order: int | None


def matches_condition_values(
    values: dict[str, Any],
    conditions: Sequence[FieldCondition],
) -> bool:
    if not conditions:
        return True
    groups: list[list[bool]] = [[]]
    for item in sorted(conditions, key=lambda cond: cond.sort_order or 0):
        groups[-1].append(_match_one(values.get(item.source_field_name), item))
        if item.logic_relation == "or":
            groups.append([])
    return any(all(group) for group in groups if group)


def _match_one(raw_value: Any, condition: FieldCondition) -> bool:
    operator = condition.operator.strip()
    kind = normalize_field_kind(condition.field_type)
    text = "" if raw_value is None else str(raw_value)
    target = condition.filter_value.strip()
    if operator in {"为空", "is_empty"}:
        return text.strip() == ""
    if operator in {"不为空", "not_empty"}:
        return text.strip() != ""
    if operator in {"包含", "contains"}:
        return target in text
    if operator in {"不包含", "not_contains"}:
        return target not in text
    if kind == "boolean":
        value = _to_bool(text)
        expected = _to_bool(target)
        if value is None or expected is None:
            return False
        if operator in {"等于", "=", "eq"}:
            return value == expected
        if operator in {"不等于", "!=", "ne"}:
            return value != expected
    if kind in {"numeric", "datetime"} and operator in {"等于", "=", "eq", "不等于", "!=", "ne"}:
        value = _to_comparable(text, kind)
        expected = _to_comparable(target, kind)
        if value is None or expected is None:
            return False
        matched = value == expected
        return not matched if operator in {"不等于", "!=", "ne"} else matched
    if operator in {"等于", "=", "eq"}:
        return text == target
    if operator in {"不等于", "!=", "ne"}:
        return text != target
    if operator in {"大于", "大于等于", "小于", "小于等于", "介于", "不介于"}:
        value = _to_comparable(text, kind)
        start = _to_comparable(condition.filter_value, kind)
        end = _to_comparable(condition.filter_value_end, kind)
        if value is None or start is None:
            return False
        if operator == "大于":
            return value > start
        if operator == "大于等于":
            return value >= start
        if operator == "小于":
            return value < start
        if operator == "小于等于":
            return value <= start
        if end is None:
            return False
        matched = start <= value <= end
        return not matched if operator == "不介于" else matched
    return True


def _to_comparable(value: Any, kind: str) -> Decimal | datetime | str | None:
    if kind == "numeric":
        return _to_decimal(value)
    if kind == "datetime":
        return _to_datetime(value)
    return None


def _to_decimal(value: Any) -> Decimal | None:
    try:
        parsed = Decimal(str(value).strip().rstrip("%"))
    except (TypeError, InvalidOperation):
        return None
    return parsed if parsed.is_finite() else None


def _to_datetime(value: Any) -> datetime | None:
    clean = str(value or "").strip()
    if not clean:
        return None
    try:
        if len(clean) == 10:
            return datetime.combine(date.fromisoformat(clean), datetime.min.time())
        return datetime.fromisoformat(clean)
    except ValueError:
        return None


def _to_bool(value: Any) -> bool | None:
    clean = str(value or "").strip().lower()
    normalized = BOOLEAN_VALUES.get(clean)
    if normalized is None:
        return None
    return normalized == "true"
