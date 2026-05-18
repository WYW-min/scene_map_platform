from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domains.scene_categories import AREA_VALUES, split_keywords


class ProjectOption(BaseModel):
    id: int
    name: str
    project_code: str
    owner_name: str
    status: str


class ParentCategoryInput(BaseModel):
    mode: Literal["existing", "new"]
    id: int | None = None
    name: str | None = None
    definition: str = ""


class SceneCategoryCreate(BaseModel):
    project_id: int
    level_1: ParentCategoryInput
    level_2: ParentCategoryInput
    level_3_name: str = Field(min_length=1, max_length=80)
    level_3_definition: str = Field(default="", max_length=500)
    keywords: list[str] | str = Field(default_factory=list)
    area: str
    remark: str = Field(default="", max_length=500)

    @field_validator("keywords")
    @classmethod
    def normalize_keywords(cls, value: list[str] | str) -> list[str]:
        keywords = split_keywords(value)
        if not keywords:
            raise ValueError("场景关键词不能为空")
        return keywords

    @model_validator(mode="after")
    def validate_new_category_definitions(self) -> "SceneCategoryCreate":
        if self.level_2.mode == "new" and not self.level_2.definition.strip():
            raise ValueError("二级分类定义不能为空")
        return self


class SceneCategoryUpdate(BaseModel):
    level_3_name: str = Field(min_length=1, max_length=80)
    level_3_definition: str = Field(default="", max_length=500)
    keywords: list[str] | str = Field(default_factory=list)
    area: str
    remark: str = Field(default="", max_length=500)

    @field_validator("keywords")
    @classmethod
    def normalize_keywords(cls, value: list[str] | str) -> list[str]:
        keywords = split_keywords(value)
        if not keywords:
            raise ValueError("场景关键词不能为空")
        return keywords


class SceneCategoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: int
    project_name: str
    project_owner_name: str
    level_1_id: int
    level_1_name: str
    level_1_definition: str
    level_2_id: int
    level_2_name: str
    level_2_definition: str
    level_3_id: int
    level_3_name: str
    level_3_definition: str
    keywords: list[str]
    area: str
    remark: str
    created_by_id: str
    created_by: str
    created_at: datetime
    updated_by_id: str
    updated_by: str
    updated_at: datetime


class SceneCategoryList(BaseModel):
    items: list[SceneCategoryItem]
    total: int


class CategoryCandidate(BaseModel):
    id: int
    name: str
    definition: str


class ImportErrorItem(BaseModel):
    row_number: int
    field: str
    message: str


class ImportWarningItem(BaseModel):
    row_number: int
    field: str
    message: str


class SceneCategoryImportRow(BaseModel):
    project_id: int
    level_1_name: str
    level_1_definition: str = ""
    level_2_name: str
    level_2_definition: str = ""
    level_3_name: str
    level_3_definition: str = ""
    keywords: str | list[str] = ""
    area: str = AREA_VALUES[0]
    remark: str = ""
    source_row_number: int | None = Field(default=None, exclude=True)
    source_field_labels: dict[str, str] = Field(default_factory=dict, exclude=True)

    @field_validator("keywords")
    @classmethod
    def normalize_keywords(cls, value: str | list[str]) -> list[str]:
        return split_keywords(value)


class SceneCategoryImportValidateRequest(BaseModel):
    rows: list[SceneCategoryImportRow]


class SceneCategoryImportCommitRequest(BaseModel):
    import_batch_id: str
