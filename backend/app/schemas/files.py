from __future__ import annotations

from pydantic import BaseModel, Field


class FileAssetItem(BaseModel):
    file_code: str
    url: str
    original_filename: str
    content_type: str
    file_size_bytes: int


class SceneCategoryImageItem(FileAssetItem):
    sort_order: int


class FileUploadFailureReport(BaseModel):
    action: str = Field(default="upload_scene_image", max_length=64)
    endpoint: str = Field(default="", max_length=200)
    status_code: int | None = Field(default=None, ge=100, le=599)
    message: str = Field(default="", max_length=500)
    filename: str = Field(default="", max_length=255)
    content_type: str = Field(default="", max_length=120)
    file_size_bytes: int | None = Field(default=None, ge=0)
    failure_stage: str = Field(default="gateway", max_length=64)
