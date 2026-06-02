from __future__ import annotations

from dataclasses import dataclass

from app.domains.standard_rules import logic_relation_label


@dataclass(frozen=True)
class NormalizedRuleItem:
    sort_order: int
    source_field_name: str
    field_type: str
    field_label: str
    operator: str
    compare_value: str
    compare_value_end: str
    weight: int
    logic_relation: str
    remark: str

    def to_snapshot(self) -> dict:
        return {
            "sort_order": self.sort_order,
            "source_field_name": self.source_field_name,
            "field_type": self.field_type,
            "field_label": self.field_label,
            "operator": self.operator,
            "compare_value": self.compare_value,
            "compare_value_end": self.compare_value_end,
            "weight": self.weight,
            "logic_relation": self.logic_relation,
            "logic_relation_label": logic_relation_label(self.logic_relation),
            "remark": self.remark,
        }


def snapshot_to_normalized_items(snapshot: list[dict]) -> list[NormalizedRuleItem]:
    return [
        NormalizedRuleItem(
            sort_order=int(item["sort_order"]),
            source_field_name=str(item["source_field_name"]),
            field_type=str(item["field_type"]),
            field_label=str(item["field_label"]),
            operator=str(item["operator"]),
            compare_value=str(item["compare_value"]),
            compare_value_end=str(item["compare_value_end"]),
            weight=int(item["weight"]),
            logic_relation=str(item["logic_relation"]),
            remark=str(item["remark"]),
        )
        for item in snapshot
    ]
