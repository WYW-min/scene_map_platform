from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnnotationConditionPayload(BaseModel):
    source_field_name: str = Field(min_length=1, max_length=120)
    field_type: str = Field(default="string", max_length=64)
    operator: str = Field(default="等于", max_length=32)
    filter_value: str = Field(default="", max_length=500)
    filter_value_end: str = Field(default="", max_length=500)
    logic_relation: str = Field(default="and", max_length=16)
    sort_order: int = Field(default=1, ge=1)


class AnnotationBatchCreate(BaseModel):
    project_id: int
    batch_name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    limit_count: int = Field(default=100, ge=1)
    conditions: list[AnnotationConditionPayload] = Field(default_factory=list)


class AnnotationSampleCountRequest(BaseModel):
    project_id: int
    limit_count: int = Field(default=100, ge=1)
    conditions: list[AnnotationConditionPayload] = Field(default_factory=list)


class AnnotationBatchPublishAssignment(BaseModel):
    target_user_id: str = Field(min_length=1, max_length=128)
    target_user_name: str = Field(min_length=1, max_length=80)
    assign_count: int = Field(default=100, ge=1, le=10000)
    conditions: list[AnnotationConditionPayload] = Field(default_factory=list)


class AnnotationBatchPublishRequest(BaseModel):
    assignments: list[AnnotationBatchPublishAssignment] = Field(min_length=1)


class AnnotationBatchAssignmentPreviewItem(BaseModel):
    assignment_index: int
    target_user_id: str
    target_user_name: str
    expected_count: int
    matched_count: int
    assigned_count: int
    remaining_count: int
    insufficient: bool


class AnnotationBatchAssignmentPreview(BaseModel):
    batch_id: int
    task_total: int
    assigned_count: int
    remaining_count: int
    default_assigned_count: int = 0
    default_assignee_id: str = ""
    default_assignee_name: str = ""
    items: list[AnnotationBatchAssignmentPreviewItem]


class AnnotationResultPayload(BaseModel):
    annotation_item_id: int
    result_option_id: int
    remark: str = Field(default="", max_length=1000)


class AnnotationTaskSaveRequest(BaseModel):
    task_version: int = Field(ge=1)
    results: list[AnnotationResultPayload] = Field(min_length=1)


class AnnotationTaskTransferRequest(BaseModel):
    task_version: int = Field(ge=1)
    target_user_id: str = Field(min_length=1, max_length=128)
    target_user_name: str = Field(min_length=1, max_length=80)


class AnnotationBatchTaskTransferItem(BaseModel):
    task_id: int
    task_version: int = Field(ge=1)


class AnnotationBatchTaskTransferRequest(BaseModel):
    target_user_id: str = Field(min_length=1, max_length=128)
    target_user_name: str = Field(min_length=1, max_length=80)
    tasks: list[AnnotationBatchTaskTransferItem] = Field(min_length=1)


class AnnotationQualityPackageRequest(BaseModel):
    count: int = Field(default=10, ge=1, le=1000)
    conditions: list[AnnotationConditionPayload] = Field(default_factory=list)


class AnnotationQualityReviewItem(BaseModel):
    task_id: int
    decision: str = Field(default="", max_length=16)


class AnnotationQualitySaveRequest(BaseModel):
    remark: str = Field(default="", max_length=1000)
    reviews: list[AnnotationQualityReviewItem] = Field(default_factory=list)


class AnnotationQualityRejectRequest(BaseModel):
    reason: str = Field(default="", max_length=1000)
    remark: str = Field(default="", max_length=1000)
    reviews: list[AnnotationQualityReviewItem] = Field(default_factory=list)


class AnnotationCondition(BaseModel):
    id: int | None = None
    source_field_name: str
    field_label: str = ""
    field_type: str
    operator: str
    filter_value: str
    filter_value_end: str
    logic_relation: str
    sort_order: int


class AnnotationBatchListItem(BaseModel):
    id: int
    batch_code: str
    batch_name: str
    project_id: int
    project_code: str
    project_name: str
    description: str
    status: str
    status_label: str
    task_total: int
    annotated_count: int
    progress: int
    my_task_total: int = 0
    my_annotated_count: int = 0
    my_progress: int = 0
    reject_count: int = 0
    latest_reject_reason: str = ""
    annotator_count: int
    sample_condition_count: int
    sample_conditions: list[AnnotationCondition] = Field(default_factory=list)
    created_by_id: str
    created_by: str
    created_at: datetime
    updated_by_id: str
    updated_by: str
    updated_at: datetime
    published_at: datetime | None = None
    completed_at: datetime | None = None
    quality_completed_at: datetime | None = None
    closed_at: datetime | None = None


class AnnotationBatchFilterOption(BaseModel):
    value: str
    label: str


class AnnotationBatchList(BaseModel):
    items: list[AnnotationBatchListItem]
    total: int
    status_options: list[AnnotationBatchFilterOption] = Field(default_factory=list)
    created_by_options: list[AnnotationBatchFilterOption] = Field(default_factory=list)
    updated_by_options: list[AnnotationBatchFilterOption] = Field(default_factory=list)


class AnnotationTaskListItem(BaseModel):
    id: int
    task_code: str
    row_index: int
    current_handler_id: str
    current_handler: str
    status: str
    status_label: str
    task_version: int
    sample_snapshot: dict[str, Any]
    prediction_result: str
    prediction_method: str


class AnnotationTaskList(BaseModel):
    items: list[AnnotationTaskListItem]
    total: int
    display_fields: list[dict[str, Any]]


class AnnotationTaskDetail(AnnotationTaskListItem):
    annotation_items: list[dict[str, Any]]
    result_options: list[dict[str, Any]]
    current_results: list[dict[str, Any]]


class AnnotationBatchDetail(AnnotationBatchListItem):
    conditions: list[AnnotationCondition]
    task_summary: dict[str, int]


class AnnotationBatchAssignmentSummaryItem(BaseModel):
    handler_id: str
    handler_name: str
    assigned_count: int
    annotated_count: int
    progress: float


class AnnotationBatchAssignmentSummary(BaseModel):
    batch_id: int
    batch_code: str
    batch_name: str
    task_total: int
    annotated_count: int
    progress: float
    my_task_total: int = 0
    my_annotated_count: int = 0
    my_progress: float = 0
    items: list[AnnotationBatchAssignmentSummaryItem]


class AnnotationOverviewMetric(BaseModel):
    total_tasks: int
    annotated_tasks: int
    annotation_completion_rate: float
    recognition_accuracy: float


class AnnotationOverviewMyMetric(BaseModel):
    assigned_tasks: int
    annotated_tasks: int
    pending_tasks: int
    completion_rate: float
    quality_pass_rate: float | None = None


class AnnotationOverviewDisplayConfig(BaseModel):
    display_modules: list[str] = Field(default_factory=list)
    positive_result_codes: list[str] = Field(default_factory=list)
    coverage_condition_count: int = 0


class AnnotationOverviewAnnotatedDistribution(BaseModel):
    annotated: int
    unannotated: int


class AnnotationOverviewBatchCompletionRanking(BaseModel):
    batch_id: int
    batch_code: str
    batch_name: str
    task_total: int
    annotated_count: int
    completion_rate: float
    progress: int
    coverage: float | None = None
    coverage_count: int | None = None


class AnnotationOverviewBatchRecognitionAccuracy(BaseModel):
    batch_id: int
    batch_code: str
    batch_name: str
    task_total: int
    annotated_count: int
    pass_count: int
    accuracy: float
    completion_rate: float


class AnnotationOverviewAnnotationItemAccuracyMetric(BaseModel):
    item_id: int
    source_field_name: str
    item_label: str
    total: int
    passed: int
    accuracy: float


class AnnotationOverviewAnnotationItemAccuracyByBatch(BaseModel):
    batch_id: int
    batch_code: str
    batch_name: str
    items: list[AnnotationOverviewAnnotationItemAccuracyMetric]


class AnnotationOverviewMyTaskBatch(BaseModel):
    index: int
    batch_id: int
    batch_code: str
    batch_name: str
    created_by: str
    created_at: datetime
    assigned_count: int
    annotated_count: int
    status: str
    status_label: str
    completion_rate: float
    quality_pass_rate: float | None = None


class AnnotationOverview(BaseModel):
    metrics: AnnotationOverviewMetric
    my_metrics: AnnotationOverviewMyMetric
    display_config: AnnotationOverviewDisplayConfig
    annotated_distribution: AnnotationOverviewAnnotatedDistribution
    batch_completion_rankings: list[AnnotationOverviewBatchCompletionRanking] = Field(
        default_factory=list
    )
    batch_recognition_accuracy: list[AnnotationOverviewBatchRecognitionAccuracy] = Field(
        default_factory=list
    )
    annotation_item_accuracy_by_batch: list[AnnotationOverviewAnnotationItemAccuracyByBatch] = (
        Field(default_factory=list)
    )
    my_task_batches: list[AnnotationOverviewMyTaskBatch] = Field(default_factory=list)
