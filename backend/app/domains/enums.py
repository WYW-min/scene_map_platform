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
    REJECTED = "rejected"


class AnnotationConditionType(StrEnum):
    SAMPLE = "sample"
    ASSIGNMENT = "assignment"


class AnnotationTaskAssignmentOperationType(StrEnum):
    PUBLISH_ASSIGN = "publish_assign"
    PUBLISH_ASSIGN_DEFAULT = "publish_assign_default"
    TRANSFER = "transfer"
    BATCH_TRANSFER = "batch_transfer"


class AnnotationQualityResult(StrEnum):
    PASSED = "passed"
    REJECTED = "rejected"


class AnnotationQualityDecision(StrEnum):
    PENDING = "pending"
    PASS = "pass"
    FAIL = "fail"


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


class SceneCategoryStatus(StrEnum):
    DRAFT = "draft"
    OFFICIAL = "official"


class RuntimeInstanceStatus(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"


class RuntimeHealthStatus(StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    STOPPED = "stopped"


class ImportJobType(StrEnum):
    SCENE_CATEGORY = "scene_category"
    STANDARD_RULE = "standard_rule"


class ImportJobStatus(StrEnum):
    VALIDATING = "validating"
    VALIDATION_REJECTED = "validation_rejected"
    VALIDATION_ERROR = "validation_error"
    VALIDATED = "validated"
    RUNNING = "running"
    PAUSED = "paused"
    RESETTING = "resetting"
    SUCCEEDED = "succeeded"
    FAILED_RETRYABLE = "failed_retryable"
    FAILED = "failed"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class FileAssetStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class AuditOperationResult(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"


class AuditOperationType(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    IMPORT = "import"
    PUBLISH = "publish"
    OFFLINE = "offline"
    ENABLE = "enable"
    DISABLE = "disable"
    CLOSE = "close"
    TRANSFER = "transfer"
    ANNOTATE = "annotate"
    COMPLETE = "complete"
    QUALITY = "quality"
    REJECT = "reject"


class AuditTargetType(StrEnum):
    PROJECT = "project"
    SCENE_CATEGORY_PURPOSE = "scene_category_purpose"
    STANDARD_RULE = "standard_rule"
    IMPORT_JOB = "import_job"
    ANNOTATION_BATCH = "annotation_batch"
    ANNOTATION_TASK = "annotation_task"
    ANNOTATION_QUALITY = "annotation_quality"


class AuditModuleCode(StrEnum):
    INFORMATION_PROJECT = "information.project"
    INFORMATION_SCENE = "information.scene"
    STANDARD_RULE = "standard.rule"
    ANNOTATION_OVERVIEW = "annotation.overview"
    ANNOTATION_MANAGEMENT = "annotation.management"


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
    EnumOption(AnnotationTaskStatus.REJECTED.value, "已打回"),
)

ANNOTATION_TASK_STATUS_LABELS = {
    item.value: item.label for item in ANNOTATION_TASK_STATUS_OPTIONS
}

ANNOTATION_CONDITION_TYPE_OPTIONS = (
    EnumOption(AnnotationConditionType.SAMPLE.value, "样本筛选条件"),
    EnumOption(AnnotationConditionType.ASSIGNMENT.value, "任务分配条件"),
)

ANNOTATION_CONDITION_TYPE_LABELS = {
    item.value: item.label for item in ANNOTATION_CONDITION_TYPE_OPTIONS
}

ANNOTATION_TASK_ASSIGNMENT_OPERATION_TYPE_OPTIONS = (
    EnumOption(AnnotationTaskAssignmentOperationType.PUBLISH_ASSIGN.value, "发布分配"),
    EnumOption(
        AnnotationTaskAssignmentOperationType.PUBLISH_ASSIGN_DEFAULT.value,
        "发布默认分配",
    ),
    EnumOption(AnnotationTaskAssignmentOperationType.TRANSFER.value, "转交"),
    EnumOption(AnnotationTaskAssignmentOperationType.BATCH_TRANSFER.value, "批量转交"),
)

ANNOTATION_TASK_ASSIGNMENT_OPERATION_TYPE_LABELS = {
    item.value: item.label for item in ANNOTATION_TASK_ASSIGNMENT_OPERATION_TYPE_OPTIONS
}

ANNOTATION_QUALITY_RESULT_OPTIONS = (
    EnumOption(AnnotationQualityResult.PASSED.value, "质检通过"),
    EnumOption(AnnotationQualityResult.REJECTED.value, "质检打回"),
)

ANNOTATION_QUALITY_RESULT_LABELS = {
    item.value: item.label for item in ANNOTATION_QUALITY_RESULT_OPTIONS
}

ANNOTATION_QUALITY_DECISION_OPTIONS = (
    EnumOption(AnnotationQualityDecision.PENDING.value, "待定"),
    EnumOption(AnnotationQualityDecision.PASS.value, "通过"),
    EnumOption(AnnotationQualityDecision.FAIL.value, "不通过"),
)

ANNOTATION_QUALITY_DECISION_LABELS = {
    **{item.value: item.label for item in ANNOTATION_QUALITY_DECISION_OPTIONS},
    "": "待定",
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

SCENE_CATEGORY_STATUS_OPTIONS = (
    EnumOption(SceneCategoryStatus.DRAFT.value, "草稿"),
    EnumOption(SceneCategoryStatus.OFFICIAL.value, "正式"),
)

SCENE_CATEGORY_STATUS_LABELS = {
    item.value: item.label for item in SCENE_CATEGORY_STATUS_OPTIONS
}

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

IMPORT_JOB_TYPE_OPTIONS = (
    EnumOption(ImportJobType.SCENE_CATEGORY.value, "场景分类导入"),
    EnumOption(ImportJobType.STANDARD_RULE.value, "标准规则导入"),
)

IMPORT_JOB_TYPE_LABELS = {
    item.value: item.label for item in IMPORT_JOB_TYPE_OPTIONS
}

IMPORT_JOB_STATUS_OPTIONS = (
    EnumOption(ImportJobStatus.VALIDATING.value, "校验中"),
    EnumOption(ImportJobStatus.VALIDATED.value, "校验通过"),
    EnumOption(ImportJobStatus.VALIDATION_REJECTED.value, "校验未通过"),
    EnumOption(ImportJobStatus.VALIDATION_ERROR.value, "校验异常"),
    EnumOption(ImportJobStatus.RUNNING.value, "写入中"),
    EnumOption(ImportJobStatus.PAUSED.value, "已中断"),
    EnumOption(ImportJobStatus.RESETTING.value, "取消写入中"),
    EnumOption(ImportJobStatus.SUCCEEDED.value, "写入成功"),
    EnumOption(ImportJobStatus.FAILED_RETRYABLE.value, "可重试失败"),
    EnumOption(ImportJobStatus.FAILED.value, "失败"),
    EnumOption(ImportJobStatus.CANCELLING.value, "取消中"),
    EnumOption(ImportJobStatus.CANCELLED.value, "已取消"),
    EnumOption(ImportJobStatus.EXPIRED.value, "已过期"),
)

IMPORT_JOB_STATUS_LABELS = {
    item.value: item.label for item in IMPORT_JOB_STATUS_OPTIONS
}

FILE_ASSET_STATUS_OPTIONS = (
    EnumOption(FileAssetStatus.ACTIVE.value, "有效"),
    EnumOption(FileAssetStatus.INACTIVE.value, "无效"),
)

FILE_ASSET_STATUS_LABELS = {
    item.value: item.label for item in FILE_ASSET_STATUS_OPTIONS
}

AUDIT_OPERATION_RESULT_OPTIONS = (
    EnumOption(AuditOperationResult.SUCCESS.value, "成功"),
    EnumOption(AuditOperationResult.FAILURE.value, "失败"),
)

AUDIT_OPERATION_RESULT_LABELS = {
    item.value: item.label for item in AUDIT_OPERATION_RESULT_OPTIONS
}

AUDIT_OPERATION_TYPE_OPTIONS = (
    EnumOption(AuditOperationType.CREATE.value, "新建"),
    EnumOption(AuditOperationType.UPDATE.value, "编辑"),
    EnumOption(AuditOperationType.DELETE.value, "删除"),
    EnumOption(AuditOperationType.IMPORT.value, "导入"),
    EnumOption(AuditOperationType.PUBLISH.value, "发布"),
    EnumOption(AuditOperationType.OFFLINE.value, "下线"),
    EnumOption(AuditOperationType.ENABLE.value, "启用"),
    EnumOption(AuditOperationType.DISABLE.value, "停用"),
    EnumOption(AuditOperationType.CLOSE.value, "关闭"),
    EnumOption(AuditOperationType.TRANSFER.value, "转交"),
    EnumOption(AuditOperationType.ANNOTATE.value, "标注"),
    EnumOption(AuditOperationType.COMPLETE.value, "完成"),
    EnumOption(AuditOperationType.QUALITY.value, "质检"),
    EnumOption(AuditOperationType.REJECT.value, "打回"),
)

AUDIT_OPERATION_TYPE_LABELS = {
    item.value: item.label for item in AUDIT_OPERATION_TYPE_OPTIONS
}

AUDIT_TARGET_TYPE_OPTIONS = (
    EnumOption(AuditTargetType.PROJECT.value, "项目"),
    EnumOption(AuditTargetType.SCENE_CATEGORY_PURPOSE.value, "场景分类"),
    EnumOption(AuditTargetType.STANDARD_RULE.value, "标准规则"),
    EnumOption(AuditTargetType.IMPORT_JOB.value, "导入任务"),
    EnumOption(AuditTargetType.ANNOTATION_BATCH.value, "标注批次"),
    EnumOption(AuditTargetType.ANNOTATION_TASK.value, "标注任务"),
    EnumOption(AuditTargetType.ANNOTATION_QUALITY.value, "标注质检"),
)

AUDIT_TARGET_TYPE_LABELS = {
    item.value: item.label for item in AUDIT_TARGET_TYPE_OPTIONS
}

AUDIT_MODULE_CODE_OPTIONS = (
    EnumOption(AuditModuleCode.INFORMATION_PROJECT.value, "信息配置-项目信息"),
    EnumOption(AuditModuleCode.INFORMATION_SCENE.value, "信息配置-场景信息"),
    EnumOption(AuditModuleCode.STANDARD_RULE.value, "标准规则库"),
    EnumOption(AuditModuleCode.ANNOTATION_OVERVIEW.value, "数据标注-数据概览"),
    EnumOption(AuditModuleCode.ANNOTATION_MANAGEMENT.value, "数据标注-标注管理"),
)

AUDIT_MODULE_CODE_LABELS = {
    item.value: item.label for item in AUDIT_MODULE_CODE_OPTIONS
}
