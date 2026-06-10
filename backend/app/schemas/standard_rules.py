from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domains.enums import (
    STANDARD_RULE_STATUS_LABELS,
    STANDARD_RULE_TYPE_LABELS,
    StandardRuleStatus,
)
from app.schemas.imports import ImportErrorItem, ImportWarningItem


class RuleCategoryPath(BaseModel):
    project_id: int
    level_1_id: int
    level_1_name: str
    level_2_id: int
    level_2_name: str
    level_3_id: int
    level_3_name: str
    area: str


class RuleFieldCandidate(BaseModel):
    source_field_name: str
    field_type: str
    default_label: str
    field_kind: str
    operators: list[str]


class RuleStatusFilterOption(BaseModel):
    status: str
    status_label: str


class StandardRuleFilterOptions(BaseModel):
    rule_names: list[str]
    created_by: list[str]
    statuses: list[RuleStatusFilterOption]
    category_paths: list[RuleCategoryPath]


class StandardRuleItemPayload(BaseModel):
    source_field_name: str = Field(default="", max_length=120)
    field_type: str = Field(default="", max_length=64)
    field_label: str = Field(default="", max_length=120)
    operator: str = Field(default="", max_length=32)
    compare_value: str = Field(default="", max_length=500)
    compare_value_end: str = Field(default="", max_length=500)
    weight: int = Field(ge=0, le=100)
    logic_relation: str = Field(default="", max_length=16)
    remark: str = Field(default="", max_length=500)
    sort_order: int = Field(default=1, ge=1)


class StandardRuleBasePayload(BaseModel):
    project_id: int
    tertiary_category_id: int
    rule_name: str = Field(min_length=1, max_length=120)
    rule_type: str = Field(min_length=1, max_length=32)
    reference_text: str = Field(default="", max_length=2000)
    items: list[StandardRuleItemPayload] = Field(min_length=1)

    @field_validator("rule_type")
    @classmethod
    def strip_rule_type(cls, value: str) -> str:
        return value.strip()


class StandardRuleCreate(StandardRuleBasePayload):
    publish: bool = False


class StandardRuleUpdate(StandardRuleBasePayload):
    pass


class StandardRuleItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    sort_order: int
    source_field_name: str
    field_type: str
    field_label: str
    operator: str
    compare_value: str
    compare_value_end: str
    weight: int
    logic_relation: str
    logic_relation_label: str
    remark: str


class StandardRuleVersionSummary(BaseModel):
    id: int
    version_no: int
    version_label: str
    item_count: int
    weight_total: int
    logic_expression: str
    edited_by_id: str
    edited_by: str
    edited_at: datetime
    items: list[StandardRuleItem]


class StandardRuleOperationHistory(BaseModel):
    id: int
    operation_code: str
    operation_name: str
    operation_type: str
    actor_id: str
    actor_name: str
    created_at: datetime


class StandardRuleListItem(BaseModel):
    id: int
    rule_code: str
    project_id: int
    project_code: str
    project_name: str
    level_1_id: int
    level_1_name: str
    level_2_id: int
    level_2_name: str
    level_3_id: int
    level_3_name: str
    area: str
    rule_name: str
    rule_type: str
    rule_type_label: str
    status: str
    status_label: str
    current_version_id: int | None
    current_version_label: str
    version_count: int
    last_edited_by_id: str
    last_edited_by: str
    last_edited_at: datetime
    item_count: int
    weight_total: int
    logic_expression: str
    reference_text: str
    created_by_id: str
    created_by: str
    created_at: datetime
    updated_by_id: str
    updated_by: str
    updated_at: datetime
    published_at: datetime | None
    offline_at: datetime | None


class StandardRuleDetail(StandardRuleListItem):
    current_items: list[StandardRuleItem]
    versions: list[StandardRuleVersionSummary]
    operation_history: list[StandardRuleOperationHistory]


class StandardRuleList(BaseModel):
    items: list[StandardRuleListItem]
    total: int


class StandardRuleImportRow(BaseModel):
    project_id: int = 0
    level_1_name: str
    level_2_name: str
    level_3_name: str
    rule_name: str
    rule_type: str
    item_order: int
    source_field_name: str
    operator: str
    compare_value: str = ""
    weight: int
    logic_relation: str = ""
    reference_text: str = ""
    source_row_number: int | None = None
    source_field_labels: dict[str, str] = Field(default_factory=dict, exclude=True)


class StandardRuleImportValidateRequest(BaseModel):
    rows: list[StandardRuleImportRow]


class StandardRuleImportCommitRequest(BaseModel):
    import_batch_id: str


class StandardRuleImportValidateResult(BaseModel):
    valid: bool
    import_batch_id: str | None = None
    errors: list[ImportErrorItem]
    warnings: list[ImportWarningItem]
    rows: list[StandardRuleImportRow]
    summary: dict[str, int]


STATUS_LABELS = STANDARD_RULE_STATUS_LABELS
TYPE_LABELS = STANDARD_RULE_TYPE_LABELS
DEFAULT_RULE_STATUS = StandardRuleStatus.UNPUBLISHED.value
