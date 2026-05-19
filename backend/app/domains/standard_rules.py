from __future__ import annotations

from datetime import date, datetime

from app.core.exceptions import SceneMapError
from app.domains.enums import StandardRuleType

TEXT_OPERATORS = ("包含", "不包含", "为空", "等于", "不等于")
NUMERIC_OPERATORS = ("介于", "不介于", "大于", "大于等于", "小于", "小于等于")
DATETIME_OPERATORS = ("介于",)
BETWEEN_OPERATORS = {"介于", "不介于"}

LOGIC_RELATION_LABELS = {
    "and": "且",
    "or": "或",
    "": "",
}
LOGIC_RELATION_VALUES = {label: value for value, label in LOGIC_RELATION_LABELS.items()}
LOGIC_RELATION_VALUES.update({"AND": "and", "OR": "or", "and": "and", "or": "or"})

RULE_TYPE_VALUES = {
    "确定性": StandardRuleType.DETERMINISTIC.value,
    "deterministic": StandardRuleType.DETERMINISTIC.value,
    "非确定性": StandardRuleType.NON_DETERMINISTIC.value,
    "non_deterministic": StandardRuleType.NON_DETERMINISTIC.value,
}


def normalize_rule_type(value: str) -> str:
    normalized = RULE_TYPE_VALUES.get(value.strip())
    if not normalized:
        raise SceneMapError("INVALID_PARAM", "规则类型不在可选范围内")
    return normalized


def normalize_logic_relation(value: str | None) -> str:
    clean = str(value or "").strip()
    if clean == "":
        return ""
    normalized = LOGIC_RELATION_VALUES.get(clean)
    if normalized not in ("and", "or"):
        raise SceneMapError("INVALID_PARAM", "规则项连接关系只能为且或或")
    return normalized


def logic_relation_label(value: str | None) -> str:
    return LOGIC_RELATION_LABELS.get(str(value or ""), "")


def normalize_field_kind(field_type: str) -> str:
    clean = field_type.strip().lower()
    clean = _unwrap_clickhouse_type(clean)
    if any(token in clean for token in ("date", "time")):
        return "datetime"
    if (
        clean in {"integer", "bigint", "smallint", "tinyint", "double", "numeric", "number"}
        or clean.startswith(("int", "uint", "float", "decimal"))
    ):
        return "numeric"
    return "text"


def _unwrap_clickhouse_type(value: str) -> str:
    clean = value.strip()
    changed = True
    while changed:
        changed = False
        for wrapper in ("nullable", "lowcardinality"):
            prefix = f"{wrapper}("
            if not (clean.startswith(prefix) and clean.endswith(")")):
                continue
            clean = clean[len(prefix) : -1].strip()
            changed = True
            break
    return clean


def operators_for_field_type(field_type: str) -> tuple[str, ...]:
    kind = normalize_field_kind(field_type)
    if kind == "numeric":
        return NUMERIC_OPERATORS
    if kind == "datetime":
        return DATETIME_OPERATORS
    return TEXT_OPERATORS


def split_between_value(value: str) -> tuple[str, str]:
    clean = value.strip()
    for separator in ("~", "～", "至", ",", "，", ";", "；"):
        if separator in clean:
            left, right = clean.split(separator, 1)
            return left.strip(), right.strip()
    return clean, ""


def validate_compare_value(
    *,
    field_type: str,
    operator: str,
    compare_value: str,
    compare_value_end: str = "",
) -> tuple[str, str]:
    if operator not in operators_for_field_type(field_type):
        raise SceneMapError("INVALID_PARAM", "操作符与字段类型不匹配")
    value = compare_value.strip()
    value_end = compare_value_end.strip()
    if operator in BETWEEN_OPERATORS and not value_end:
        value, value_end = split_between_value(value)

    kind = normalize_field_kind(field_type)
    if operator == "为空":
        return "", ""
    if operator in BETWEEN_OPERATORS:
        if not value or not value_end:
            raise SceneMapError("INVALID_PARAM", "介于类操作符必须填写起止比较值")
        _validate_value_kind(kind, value)
        _validate_value_kind(kind, value_end)
        return value, value_end
    if not value:
        raise SceneMapError("INVALID_PARAM", "比较值不能为空")
    _validate_value_kind(kind, value)
    return value, ""


def _validate_value_kind(kind: str, value: str) -> None:
    if kind == "numeric":
        try:
            float(value)
        except ValueError as exc:
            raise SceneMapError("INVALID_PARAM", "数字字段比较值必须为数字") from exc
    elif kind == "datetime":
        _parse_datetime_like(value)


def _parse_datetime_like(value: str) -> None:
    clean = value.strip().replace("/", "-")
    try:
        if len(clean) == 10:
            date.fromisoformat(clean)
        else:
            datetime.fromisoformat(clean.replace(" ", "T", 1))
    except ValueError as exc:
        raise SceneMapError("INVALID_PARAM", "日期时间字段比较值格式不正确") from exc


def make_version_label(version_no: int) -> str:
    return f"V1.{max(version_no - 1, 0)}"


def build_logic_expression(items: list[dict]) -> str:
    fragments: list[tuple[str, str]] = []
    for item in sorted(items, key=lambda row: int(row.get("sort_order") or 0)):
        label = str(item.get("field_label") or item.get("source_field_name") or "")
        operator = str(item.get("operator") or "")
        value = str(item.get("compare_value") or "")
        value_end = str(item.get("compare_value_end") or "")
        if value_end:
            value = f"{value} ~ {value_end}"
        fragment = f"{label} {operator}" if operator == "为空" else f"{label} {operator} {value}"
        fragments.append((fragment.strip(), logic_relation_label(str(item.get("logic_relation") or ""))))
    return _format_logic_groups(fragments)


def _format_logic_groups(fragments: list[tuple[str, str]]) -> str:
    if not fragments:
        return ""
    groups: list[list[str]] = [[]]
    for fragment, relation in fragments:
        if fragment:
            groups[-1].append(fragment)
        if relation == "或":
            groups.append([])
    rendered_groups: list[str] = []
    for group in groups:
        if not group:
            continue
        rendered = " 且 ".join(group)
        if len(group) > 1 and len(groups) > 1:
            rendered = f"({rendered})"
        rendered_groups.append(rendered)
    return " 或 ".join(rendered_groups)
