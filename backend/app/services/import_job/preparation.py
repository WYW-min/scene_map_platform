from __future__ import annotations

from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import ImportJobStatus, ImportJobType
from app.models.imports import ImportJob
from app.repositories.import_jobs import ImportJobRepository
from app.schemas.import_jobs import ImportJobValidateResult
from app.schemas.scene_categories import SceneCategoryImportRow
from app.schemas.standard_rules import StandardRuleImportRow
from app.services.import_job.details import job_detail
from app.services.import_job.types import (
    IMPORT_TYPE_BUTTONS,
    PreparedImportRows,
    ValidationProgressCallback,
)
from app.services.project import ProjectActor
from app.services.scene_category import SceneCategoryService
from app.services.standard_rule import StandardRuleService


def validate_import_type(import_type: str) -> str:
    clean = import_type.strip()
    if clean not in {item.value for item in ImportJobType}:
        raise SceneMapError("INVALID_PARAM", "导入类型不支持")
    return clean


def required_button_code(import_type: str) -> str:
    clean = validate_import_type(import_type)
    return IMPORT_TYPE_BUTTONS[clean]


def build_template(import_type: str) -> bytes:
    clean = validate_import_type(import_type)
    if clean == ImportJobType.SCENE_CATEGORY.value:
        return SceneCategoryService.build_import_template()
    return StandardRuleService.build_import_template()


def prepare_file(
    db: Session,
    import_type: str,
    *,
    project_id: int,
    content: bytes,
    filename: str,
    validation_progress_callback: ValidationProgressCallback | None = None,
) -> PreparedImportRows:
    clean = validate_import_type(import_type)
    if clean == ImportJobType.SCENE_CATEGORY.value:
        service = SceneCategoryService(db)
        rows, parse_errors, raw_row_count = service.parse_import_file(
            content=content,
            filename=filename,
            project_id=project_id,
        )
        notify_validation_progress(validation_progress_callback, raw_row_count, 0)
        if parse_errors:
            result = service._import_result(
                valid=False,
                rows=rows,
                errors=parse_errors,
                warnings=[],
                total_rows=raw_row_count,
            )
            return PreparedImportRows(
                result=result, rows=rows, source_row_numbers=source_row_numbers(rows)
            )
        result, prepared_rows = service.prepare_import_rows(
            rows,
            project_id=project_id,
            total_rows=raw_row_count,
            progress_callback=lambda processed: notify_validation_progress(
                validation_progress_callback,
                raw_row_count,
                processed,
            ),
        )
        return PreparedImportRows(
            result=result,
            rows=prepared_rows,
            source_row_numbers=source_row_numbers(prepared_rows),
        )

    service = StandardRuleService(db)
    rows, parse_errors, raw_row_count = service.parse_import_file(
        content=content, filename=filename
    )
    notify_validation_progress(validation_progress_callback, raw_row_count, 0)
    if parse_errors and not rows:
        result = service._import_service()._import_result(
            valid=False,
            rows=rows,
            errors=parse_errors,
            warnings=[],
            total_rows=raw_row_count,
        )
        return PreparedImportRows(
            result=result, rows=rows, source_row_numbers=source_row_numbers(rows)
        )
    result, prepared_rows = service.prepare_import_rows(
        rows,
        project_id=project_id,
        total_rows=raw_row_count,
        parse_errors=parse_errors,
        progress_callback=lambda processed: notify_validation_progress(
            validation_progress_callback,
            raw_row_count,
            processed,
        ),
    )
    return PreparedImportRows(
        result=result,
        rows=prepared_rows,
        source_row_numbers=source_row_numbers(prepared_rows),
    )


def prepare_rows(
    db: Session,
    import_type: str,
    *,
    project_id: int,
    rows: list[dict[str, Any]],
    validation_progress_callback: ValidationProgressCallback | None = None,
) -> PreparedImportRows:
    clean = validate_import_type(import_type)
    total_rows = len(rows)
    notify_validation_progress(validation_progress_callback, total_rows, 0)
    if clean == ImportJobType.SCENE_CATEGORY.value:
        parsed_rows = [SceneCategoryImportRow.model_validate(row) for row in rows]
        service = SceneCategoryService(db)
        result, prepared_rows = service.prepare_import_rows(
            parsed_rows,
            project_id=project_id,
            progress_callback=lambda processed: notify_validation_progress(
                validation_progress_callback,
                total_rows,
                processed,
            ),
        )
        return PreparedImportRows(
            result=result,
            rows=prepared_rows,
            source_row_numbers=source_row_numbers(prepared_rows),
        )
    parsed_rows = [StandardRuleImportRow.model_validate(row) for row in rows]
    service = StandardRuleService(db)
    result, prepared_rows = service.prepare_import_rows(
        parsed_rows,
        project_id=project_id,
        progress_callback=lambda processed: notify_validation_progress(
            validation_progress_callback,
            total_rows,
            processed,
        ),
    )
    return PreparedImportRows(
        result=result,
        rows=prepared_rows,
        source_row_numbers=source_row_numbers(prepared_rows),
    )


def create_job_if_valid(
    db: Session,
    repo: ImportJobRepository,
    import_type: str,
    *,
    project_id: int,
    source_filename: str,
    actor: ProjectActor,
    prepared: PreparedImportRows,
) -> ImportJobValidateResult:
    result = dict(prepared.result)
    if not result["valid"]:
        return ImportJobValidateResult.model_validate({**result, "job": None})
    job = ImportJob(
        job_code=f"IMP-{uuid4().hex}",
        import_type=validate_import_type(import_type),
        project_id=project_id,
        source_filename=(source_filename or "")[:255],
        status=ImportJobStatus.VALIDATED.value,
        total_rows=int(result["summary"]["total"]),
        valid_rows=int(result["summary"]["valid"]),
        processed_rows=0,
        succeeded_rows=0,
        error_count=len(result["errors"]),
        warning_count=len(result["warnings"]),
        errors=result["errors"],
        warnings=result["warnings"],
        result_summary={},
        message="导入校验通过，等待写入",
        created_by_id=actor.user_id,
        created_by=actor.display_name,
        updated_by_id=actor.user_id,
        updated_by=actor.display_name,
    )
    repo.add_job(job)
    repo.add_items(
        job,
        rows=[row_payload(row) for row in prepared.rows],
        source_row_numbers=prepared.source_row_numbers,
    )
    db.commit()
    detail = job_detail(job)
    result["import_batch_id"] = job.job_code
    return ImportJobValidateResult.model_validate({**result, "job": detail.model_dump()})


def create_validation_job(
    repo: ImportJobRepository,
    import_type: str,
    *,
    project_id: int,
    source_filename: str,
    actor: ProjectActor,
) -> ImportJob:
    job = ImportJob(
        job_code=f"IMP-{uuid4().hex}",
        import_type=validate_import_type(import_type),
        project_id=project_id,
        source_filename=(source_filename or "")[:255],
        status=ImportJobStatus.VALIDATING.value,
        total_rows=0,
        valid_rows=0,
        processed_rows=0,
        succeeded_rows=0,
        error_count=0,
        warning_count=0,
        errors=[],
        warnings=[],
        result_summary={},
        message="正在读取文件，请稍候",
        created_by_id=actor.user_id,
        created_by=actor.display_name,
        updated_by_id=actor.user_id,
        updated_by=actor.display_name,
    )
    repo.add_job(job)
    repo.mark_validating(job, actor_id=actor.user_id, actor_name=actor.display_name)
    return job


def row_payload(row: SceneCategoryImportRow | StandardRuleImportRow) -> dict[str, Any]:
    return row.model_dump()


def source_row_numbers(
    rows: list[SceneCategoryImportRow] | list[StandardRuleImportRow],
) -> list[int]:
    return [int(getattr(row, "source_row_number", 0) or 0) for row in rows]


def notify_validation_progress(
    callback: ValidationProgressCallback | None,
    total_rows: int,
    processed_rows: int,
) -> None:
    if callback is not None:
        callback(total_rows, processed_rows)
