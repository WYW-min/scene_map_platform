from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.routers.v1.request_helpers import actor_from_session, audit_context_from_request
from app.schemas.import_jobs import ImportJobValidateRequest
from app.services.import_job import ImportJobService

router = APIRouter(prefix="/import-jobs", tags=["import-jobs"])


@router.get(
    "/{import_type}/template",
    dependencies=[Depends(require_api_permission("api.import_job.template"))],
)
def import_template(import_type: str, db: Session = Depends(get_db)) -> Response:
    clean_type = ImportJobService.validate_import_type(import_type)
    content = ImportJobService(db).build_template(clean_type)
    filename = "scene_category_import_template.xlsx"
    if clean_type == "standard_rule":
        filename = "standard_rule_import_template.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{import_type}/validate")
async def validate_import(
    import_type: str,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.validate")),
    db: Session = Depends(get_db),
) -> dict:
    _require_import_button(snapshot, import_type)
    actor = actor_from_session(snapshot)
    project_id = _project_id_from_request(request)
    service = ImportJobService(db)
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise SceneMapError("INVALID_PARAM", "请上传导入文件")
        result = service.validate_file(
            import_type,
            project_id=project_id,
            content=await file.read(),
            filename=file.filename or "",
            actor=actor,
        )
    else:
        payload = ImportJobValidateRequest.model_validate(await request.json())
        result = service.validate_rows(
            import_type,
            project_id=project_id,
            rows=payload.rows,
            actor=actor,
        )
    if not result.valid:
        return api_response(
            result.model_dump(),
            code="IMPORT_VALIDATION_ERROR",
            message="导入校验失败",
        )
    return api_response(result.model_dump())


@router.post("/{import_type}/validate-job")
async def start_validate_import_job(
    import_type: str,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.validate")),
    db: Session = Depends(get_db),
) -> dict:
    _require_import_button(snapshot, import_type)
    actor = actor_from_session(snapshot)
    project_id = _project_id_from_request(request)
    service = ImportJobService(db)
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise SceneMapError("INVALID_PARAM", "请上传导入文件")
        detail = service.start_validation_file(
            import_type,
            project_id=project_id,
            content=await file.read(),
            filename=file.filename or "",
            actor=actor,
        )
    else:
        payload = ImportJobValidateRequest.model_validate(await request.json())
        detail = service.start_validation_rows(
            import_type,
            project_id=project_id,
            rows=payload.rows,
            actor=actor,
        )
    return api_response(detail.model_dump())


@router.get(
    "/{job_code}",
    dependencies=[Depends(require_api_permission("api.import_job.detail"))],
)
def import_job_detail(job_code: str, db: Session = Depends(get_db)) -> dict:
    return api_response(ImportJobService(db).detail(job_code).model_dump())


@router.post("/{job_code}/start")
def start_import_job(
    job_code: str,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.start")),
    db: Session = Depends(get_db),
) -> dict:
    job = ImportJobService(db).detail(job_code)
    _require_import_button(snapshot, job.import_type)
    detail = ImportJobService(db).start(
        job_code,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(detail.model_dump())


@router.post("/{job_code}/resume")
def resume_import_job(
    job_code: str,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.resume")),
    db: Session = Depends(get_db),
) -> dict:
    job = ImportJobService(db).detail(job_code)
    _require_import_button(snapshot, job.import_type)
    detail = ImportJobService(db).resume(
        job_code,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(detail.model_dump())


@router.post("/{job_code}/pause")
def pause_import_job(
    job_code: str,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.pause")),
    db: Session = Depends(get_db),
) -> dict:
    job = ImportJobService(db).detail(job_code)
    _require_import_button(snapshot, job.import_type)
    detail = ImportJobService(db).pause(job_code, actor=actor_from_session(snapshot))
    return api_response(detail.model_dump())


@router.post("/{job_code}/reset")
def reset_import_job_write(
    job_code: str,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.reset")),
    db: Session = Depends(get_db),
) -> dict:
    job = ImportJobService(db).detail(job_code)
    _require_import_button(snapshot, job.import_type)
    detail = ImportJobService(db).reset_write(job_code, actor=actor_from_session(snapshot))
    return api_response(detail.model_dump())


@router.post("/{job_code}/cancel")
def cancel_import_job(
    job_code: str,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.import_job.cancel")),
    db: Session = Depends(get_db),
) -> dict:
    job = ImportJobService(db).detail(job_code)
    _require_import_button(snapshot, job.import_type)
    detail = ImportJobService(db).cancel(job_code, actor=actor_from_session(snapshot))
    return api_response(detail.model_dump())


def _project_id_from_request(request: Request) -> int:
    project_id_text = request.query_params.get("project_id", "").strip()
    if not project_id_text:
        raise SceneMapError("INVALID_PARAM", "请选择当前项目后再导入")
    try:
        return int(project_id_text)
    except ValueError as exc:
        raise SceneMapError("INVALID_PARAM", "当前项目参数非法") from exc


def _require_import_button(snapshot: SessionSnapshot, import_type: str) -> None:
    button_code = ImportJobService.required_button_code(import_type)
    if not any(
        item.get("code") == button_code or item.get("uid") == button_code
        for item in snapshot.buttons
    ):
        raise SceneMapError("FORBIDDEN", "无权限执行当前导入操作", status_code=403)
