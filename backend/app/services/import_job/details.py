from __future__ import annotations

from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob
from app.schemas.import_jobs import ImportJobDetail, ImportJobSummary
from app.schemas.imports import ImportErrorItem, ImportWarningItem


def import_type_label(import_type: str) -> str:
    if import_type == ImportJobType.SCENE_CATEGORY.value:
        return "场景分类导入"
    if import_type == ImportJobType.STANDARD_RULE.value:
        return "标准规则导入"
    return import_type


def import_status_label(status: str) -> str:
    labels = {
        ImportJobStatus.VALIDATING.value: "校验中",
        ImportJobStatus.VALIDATED.value: "校验通过",
        ImportJobStatus.VALIDATION_REJECTED.value: "校验未通过",
        ImportJobStatus.VALIDATION_ERROR.value: "校验异常",
        ImportJobStatus.RUNNING.value: "写入中",
        ImportJobStatus.PAUSED.value: "已中断",
        ImportJobStatus.RESETTING.value: "取消写入中",
        ImportJobStatus.SUCCEEDED.value: "写入成功",
        ImportJobStatus.FAILED_RETRYABLE.value: "可重试失败",
        ImportJobStatus.FAILED.value: "失败",
        ImportJobStatus.CANCELLING.value: "取消中",
        ImportJobStatus.CANCELLED.value: "已取消",
        ImportJobStatus.EXPIRED.value: "已过期",
    }
    return labels.get(status, status)


def job_detail(job: ImportJob) -> ImportJobDetail:
    total = max(job.total_rows, 0)
    progress = 100 if job.status == ImportJobStatus.SUCCEEDED.value else 0
    if total > 0:
        progress = min(100, int(job.processed_rows * 100 / total))
    summary = ImportJobSummary(
        total=job.total_rows,
        valid=job.valid_rows,
        processed=job.processed_rows,
        succeeded=job.succeeded_rows,
    )
    return ImportJobDetail(
        import_batch_id=job.job_code,
        job_code=job.job_code,
        import_type=job.import_type,
        import_type_label=import_type_label(job.import_type),
        project_id=job.project_id,
        source_filename=job.source_filename,
        status=job.status,
        status_label=import_status_label(job.status),
        total_rows=job.total_rows,
        valid_rows=job.valid_rows,
        processed_rows=job.processed_rows,
        succeeded_rows=job.succeeded_rows,
        error_count=job.error_count,
        warning_count=job.warning_count,
        progress_percent=progress,
        message=job.message,
        errors=[ImportErrorItem.model_validate(item) for item in (job.errors or [])],
        warnings=[ImportWarningItem.model_validate(item) for item in (job.warnings or [])],
        summary=summary,
        result_summary=job.result_summary or {},
    )
