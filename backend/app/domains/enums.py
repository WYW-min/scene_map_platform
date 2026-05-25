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


class SceneCategoryArea(StrEnum):
    MAINLAND_CHINA = "中国大陆"
    NON_MAINLAND_CHINA = "中国非大陆"
    OVERSEAS = "海外"


class RuntimeInstanceStatus(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"


class RuntimeHealthStatus(StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    STOPPED = "stopped"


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

SCENE_CATEGORY_AREA_OPTIONS = (
    EnumOption(SceneCategoryArea.MAINLAND_CHINA.value, "中国大陆"),
    EnumOption(SceneCategoryArea.NON_MAINLAND_CHINA.value, "中国非大陆"),
    EnumOption(SceneCategoryArea.OVERSEAS.value, "海外"),
)

SCENE_CATEGORY_AREA_LABELS = {item.value: item.label for item in SCENE_CATEGORY_AREA_OPTIONS}

RUNTIME_INSTANCE_STATUS_OPTIONS = (
    EnumOption(RuntimeInstanceStatus.RUNNING.value, "运行中"),
    EnumOption(RuntimeInstanceStatus.STOPPED.value, "已停止"),
)

RUNTIME_HEALTH_STATUS_OPTIONS = (
    EnumOption(RuntimeHealthStatus.UNKNOWN.value, "未知"),
    EnumOption(RuntimeHealthStatus.HEALTHY.value, "健康"),
    EnumOption(RuntimeHealthStatus.UNHEALTHY.value, "异常"),
    EnumOption(RuntimeHealthStatus.STOPPED.value, "已停止"),
)
