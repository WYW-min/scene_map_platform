from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.domains.enums import IMPORT_JOB_STATUS_LABELS, IMPORT_JOB_TYPE_LABELS
from app.schemas.imports import ImportErrorItem, ImportWarningItem


class ImportJobValidateRequest(BaseModel):
    rows: list[dict[str, Any]]


class ImportJobSummary(BaseModel):
    total: int
    valid: int
    processed: int = 0
    succeeded: int = 0


class ImportJobDetail(BaseModel):
    import_batch_id: str
    job_code: str
    import_type: str
    import_type_label: str
    project_id: int
    source_filename: str
    status: str
    status_label: str
    total_rows: int
    valid_rows: int
    processed_rows: int
    succeeded_rows: int
    error_count: int
    warning_count: int
    progress_percent: int
    message: str
    errors: list[ImportErrorItem]
    warnings: list[ImportWarningItem]
    summary: ImportJobSummary
    result_summary: dict[str, Any]


class ImportJobValidateResult(BaseModel):
    valid: bool
    import_batch_id: str | None = None
    errors: list[ImportErrorItem]
    warnings: list[ImportWarningItem]
    summary: dict[str, int]
    job: ImportJobDetail | None = None
    rows: list[dict[str, Any]] = []


def import_job_status_label(status: str) -> str:
    return IMPORT_JOB_STATUS_LABELS.get(status, status)


def import_job_type_label(import_type: str) -> str:
    return IMPORT_JOB_TYPE_LABELS.get(import_type, import_type)
