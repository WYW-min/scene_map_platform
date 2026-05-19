from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class EnumOption:
    value: str
    label: str


class ProjectStatus(StrEnum):
    ENABLED = "enabled"
    DISABLED = "disabled"


class StandardRuleStatus(StrEnum):
    UNPUBLISHED = "unpublished"
    ACTIVE = "active"
    OFFLINE = "offline"


class StandardRuleType(StrEnum):
    DETERMINISTIC = "deterministic"
    NON_DETERMINISTIC = "non_deterministic"


PROJECT_STATUS_OPTIONS = (
    EnumOption(ProjectStatus.ENABLED.value, "启用"),
    EnumOption(ProjectStatus.DISABLED.value, "停用"),
)

PROJECT_STATUS_LABELS = {item.value: item.label for item in PROJECT_STATUS_OPTIONS}

STANDARD_RULE_STATUS_OPTIONS = (
    EnumOption(StandardRuleStatus.UNPUBLISHED.value, "未发布"),
    EnumOption(StandardRuleStatus.ACTIVE.value, "生效中"),
    EnumOption(StandardRuleStatus.OFFLINE.value, "已下线"),
)

STANDARD_RULE_STATUS_LABELS = {
    item.value: item.label for item in STANDARD_RULE_STATUS_OPTIONS
}

STANDARD_RULE_TYPE_OPTIONS = (
    EnumOption(StandardRuleType.DETERMINISTIC.value, "确定性"),
    EnumOption(StandardRuleType.NON_DETERMINISTIC.value, "非确定性"),
)

STANDARD_RULE_TYPE_LABELS = {item.value: item.label for item in STANDARD_RULE_TYPE_OPTIONS}
