from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.domains.enums import PROJECT_STATUS_LABELS
from app.domains.project_display import default_display_modules
from app.domains.projects import DataSourceType
from app.schemas.annotation import AnnotationConditionPayload


class DataSourceOption(BaseModel):
    source_type: str
    source_name: str
    source_table: str
    description: str = ""


class DataSourceField(BaseModel):
    source_field_name: str
    field_type: str
    default_label: str


class ProjectDataSourcePayload(BaseModel):
    source_type: str = DataSourceType.CLICKHOUSE.value
    source_name: str = Field(min_length=1, max_length=120)
    source_table: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=500)


class ProjectDisplayFieldPayload(BaseModel):
    source_field_name: str = Field(min_length=1, max_length=120)
    field_type: str = Field(min_length=1, max_length=64)
    display_alias: str = Field(default="", max_length=120)
    sort_order: int = Field(default=1, ge=1)


class AnnotationItemPayload(BaseModel):
    source_field_name: str = Field(min_length=1, max_length=120)
    field_type: str = Field(min_length=1, max_length=64)
    item_alias: str = Field(default="", max_length=120)
    sort_order: int = Field(default=1, ge=1)


class AnnotationResultOptionPayload(BaseModel):
    result_name: str = Field(min_length=1, max_length=80)
    result_code: str | None = Field(default=None, max_length=80)
    sort_order: int = Field(default=1, ge=1)

    @field_validator("result_code")
    @classmethod
    def normalize_result_code(cls, value: str | None) -> str | None:
        normalized = str(value or "").strip()
        return normalized or None


class ProjectDataDisplayConfigPayload(BaseModel):
    display_modules: list[str] = Field(default_factory=default_display_modules)
    positive_result_codes: list[str] = Field(default_factory=list)
    coverage_conditions: list[AnnotationConditionPayload] = Field(default_factory=list)


class ProjectBasePayload(BaseModel):
    project_name: str = Field(min_length=1, max_length=80)
    owner_id: str = Field(default="", max_length=128)
    owner_name: str = Field(min_length=1, max_length=80)
    start_date: date
    end_date: date
    description: str = Field(default="", max_length=1000)
    data_source: ProjectDataSourcePayload
    display_fields: list[ProjectDisplayFieldPayload] = Field(min_length=1)
    annotation_items: list[AnnotationItemPayload] = Field(min_length=1)
    result_options: list[AnnotationResultOptionPayload] = Field(min_length=1)
    data_display_config: ProjectDataDisplayConfigPayload = Field(
        default_factory=ProjectDataDisplayConfigPayload
    )

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date > self.end_date:
            raise ValueError("项目开始日期不能晚于结束日期")
        return self


class ProjectCreate(ProjectBasePayload):
    pass


class ProjectUpdate(ProjectBasePayload):
    pass


class ProjectDataSource(BaseModel):
    id: int
    source_type: str
    source_name: str
    source_table: str
    description: str


class ProjectDisplayField(BaseModel):
    id: int
    source_field_name: str
    field_type: str
    display_alias: str
    sort_order: int


class AnnotationItem(BaseModel):
    id: int
    source_field_name: str
    field_type: str
    item_alias: str
    sort_order: int


class AnnotationResultOption(BaseModel):
    id: int
    result_name: str
    result_code: str
    sort_order: int


class ProjectCoverageCondition(BaseModel):
    id: int | None = None
    source_field_name: str
    field_label: str = ""
    field_type: str
    operator: str
    filter_value: str
    filter_value_end: str
    logic_relation: str
    sort_order: int


class ProjectDataDisplayConfig(BaseModel):
    display_modules: list[str] = Field(default_factory=default_display_modules)
    positive_result_codes: list[str] = Field(default_factory=list)
    coverage_conditions: list[ProjectCoverageCondition] = Field(default_factory=list)


class ProjectListItem(BaseModel):
    id: int
    project_code: str
    project_name: str
    owner_id: str
    owner_name: str
    start_date: date
    end_date: date
    description: str
    data_display_config: ProjectDataDisplayConfig = Field(default_factory=ProjectDataDisplayConfig)
    status: str
    status_label: str
    data_source_name: str | None
    data_source_table: str | None
    display_field_count: int
    annotation_item_count: int
    result_option_count: int
    created_by_id: str
    created_by: str
    created_at: datetime
    updated_by_id: str
    updated_by: str
    updated_at: datetime


class ProjectDetail(ProjectListItem):
    data_source: ProjectDataSource
    display_fields: list[ProjectDisplayField]
    annotation_items: list[AnnotationItem]
    result_options: list[AnnotationResultOption]


class ProjectList(BaseModel):
    items: list[ProjectListItem]
    total: int


class ProjectOption(BaseModel):
    id: int
    name: str
    project_code: str
    owner_name: str
    status: str


STATUS_LABELS = PROJECT_STATUS_LABELS
