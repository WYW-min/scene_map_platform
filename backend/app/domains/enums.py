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


class AnnotationBatchStatus(StrEnum):
    UNPUBLISHED = "unpublished"
    IN_PROGRESS = "in_progress"
    ANNOTATION_COMPLETED = "annotation_completed"
    REJECTED = "rejected"
    QUALITY_COMPLETED = "quality_completed"
    CLOSED = "closed"


class AnnotationTaskStatus(StrEnum):
    UNANNOTATED = "unannotated"
    ANNOTATED = "annotated"


class LogicRelation(StrEnum):
    AND = "and"
    OR = "or"


class ConditionOperator(StrEnum):
    CONTAINS = "包含"
    NOT_CONTAINS = "不包含"
    IS_EMPTY = "为空"
    IS_NOT_EMPTY = "不为空"
    EQUALS = "等于"
    NOT_EQUALS = "不等于"
    GREATER_THAN = "大于"
    GREATER_THAN_OR_EQUAL = "大于等于"
    LESS_THAN = "小于"
    LESS_THAN_OR_EQUAL = "小于等于"
    BETWEEN = "介于"
    NOT_BETWEEN = "不介于"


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

ANNOTATION_BATCH_STATUS_OPTIONS = (
    EnumOption(AnnotationBatchStatus.UNPUBLISHED.value, "未发布"),
    EnumOption(AnnotationBatchStatus.IN_PROGRESS.value, "进行中"),
    EnumOption(AnnotationBatchStatus.ANNOTATION_COMPLETED.value, "标注完成"),
    EnumOption(AnnotationBatchStatus.REJECTED.value, "已打回"),
    EnumOption(AnnotationBatchStatus.QUALITY_COMPLETED.value, "质检完成"),
    EnumOption(AnnotationBatchStatus.CLOSED.value, "已关闭"),
)

ANNOTATION_BATCH_STATUS_LABELS = {
    item.value: item.label for item in ANNOTATION_BATCH_STATUS_OPTIONS
}

ANNOTATION_TASK_STATUS_OPTIONS = (
    EnumOption(AnnotationTaskStatus.UNANNOTATED.value, "未标注"),
    EnumOption(AnnotationTaskStatus.ANNOTATED.value, "已标注"),
)

ANNOTATION_TASK_STATUS_LABELS = {
    item.value: item.label for item in ANNOTATION_TASK_STATUS_OPTIONS
}

LOGIC_RELATION_OPTIONS = (
    EnumOption(LogicRelation.AND.value, "且"),
    EnumOption(LogicRelation.OR.value, "或"),
)

LOGIC_RELATION_LABELS = {item.value: item.label for item in LOGIC_RELATION_OPTIONS}

CONDITION_OPERATOR_OPTIONS = (
    EnumOption(ConditionOperator.CONTAINS.value, "包含"),
    EnumOption(ConditionOperator.NOT_CONTAINS.value, "不包含"),
    EnumOption(ConditionOperator.IS_EMPTY.value, "为空"),
    EnumOption(ConditionOperator.IS_NOT_EMPTY.value, "不为空"),
    EnumOption(ConditionOperator.EQUALS.value, "等于"),
    EnumOption(ConditionOperator.NOT_EQUALS.value, "不等于"),
    EnumOption(ConditionOperator.GREATER_THAN.value, "大于"),
    EnumOption(ConditionOperator.GREATER_THAN_OR_EQUAL.value, "大于等于"),
    EnumOption(ConditionOperator.LESS_THAN.value, "小于"),
    EnumOption(ConditionOperator.LESS_THAN_OR_EQUAL.value, "小于等于"),
    EnumOption(ConditionOperator.BETWEEN.value, "介于"),
    EnumOption(ConditionOperator.NOT_BETWEEN.value, "不介于"),
)

CONDITION_OPERATOR_LABELS = {item.value: item.label for item in CONDITION_OPERATOR_OPTIONS}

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
