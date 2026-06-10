from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.core.permission_guard import require_any_api_permission, require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.routers.v1.request_helpers import actor_from_session, audit_context_from_request
from app.schemas.files import FileUploadFailureReport
from app.services.file_assets import FileAssetService

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/scene-images")
async def upload_scene_image(
    request: Request,
    snapshot: SessionSnapshot = Depends(
        require_any_api_permission(["api.scene.create", "api.scene.update"])
    ),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    log_extra = _file_upload_log_extra(request, actor, action="upload_scene_image")
    filename = ""
    content_type = ""
    file_size_bytes: int | None = None
    try:
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            logger.bind(
                **log_extra,
                result="failed",
                failure_stage="backend_validation",
                error_code="INVALID_PARAM",
                message="请上传场景图片",
            ).warning("file upload action failed")
            raise SceneMapError("INVALID_PARAM", "请上传场景图片")
        filename = file.filename or ""
        content_type = file.content_type or ""
        content = await file.read()
        file_size_bytes = len(content)
        item = FileAssetService(db).upload_scene_image(
            content=content,
            filename=filename,
            content_type=content_type,
            actor=actor,
        )
        logger.bind(
            **log_extra,
            result="success",
            filename=filename,
            content_type=content_type,
            file_size_bytes=file_size_bytes,
            file_code=item.file_code,
            storage_url=item.url,
        ).info("file upload action completed")
        return api_response(item.model_dump())
    except SceneMapError as exc:
        if exc.code != "INVALID_PARAM" or filename:
            logger.bind(
                **log_extra,
                result="failed",
                failure_stage="backend_validation",
                filename=filename,
                content_type=content_type,
                file_size_bytes=file_size_bytes,
                error_code=exc.code,
                message=exc.message,
            ).warning("file upload action failed")
        raise
    except Exception as exc:
        logger.bind(
            **log_extra,
            result="failed",
            failure_stage="backend_exception",
            filename=filename,
            content_type=content_type,
            file_size_bytes=file_size_bytes,
            exception_type=type(exc).__name__,
        ).exception("file upload action failed")
        raise


@router.post("/upload-failures")
def report_upload_failure(
    payload: FileUploadFailureReport,
    request: Request,
    snapshot: SessionSnapshot = Depends(
        require_any_api_permission(["api.scene.create", "api.scene.update"])
    ),
) -> dict:
    actor = actor_from_session(snapshot)
    logger.bind(
        **_file_upload_log_extra(request, actor, action=payload.action or "upload_unknown"),
        result="failed",
        failure_stage=payload.failure_stage,
        endpoint=payload.endpoint,
        status_code=payload.status_code,
        message=payload.message,
        filename=payload.filename,
        content_type=payload.content_type,
        file_size_bytes=payload.file_size_bytes,
    ).warning("file upload rejected before backend")
    return api_response({"recorded": True})


@router.post("/{file_code}/discard")
def discard_temporary_file(
    file_code: str,
    request: Request,
    snapshot: SessionSnapshot = Depends(
        require_any_api_permission(["api.scene.create", "api.scene.update"])
    ),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    discarded = FileAssetService(db).discard_temporary(file_code, actor=actor)
    logger.bind(
        **_file_upload_log_extra(request, actor, action="discard_temporary_file"),
        result="success",
        file_code=file_code,
        discarded=discarded,
    ).info("file temporary asset discard completed")
    return api_response({"discarded": discarded})


@router.get(
    "/{file_code}/content",
    dependencies=[Depends(require_api_permission("api.scene.list"))],
)
def file_content(file_code: str, db: Session = Depends(get_db)) -> Response:
    content, content_type = FileAssetService(db).get_content(file_code)
    return Response(
        content=content,
        media_type=content_type,
        headers={"Cache-Control": "private, max-age=3600"},
    )


def _file_upload_log_extra(request: Request, actor, *, action: str) -> dict:
    request_context = audit_context_from_request(request)
    return {
        "component": "file_upload",
        "action": action,
        "actor_id": actor.user_id,
        "actor_name": actor.display_name,
        "request_id": request_context.request_id,
        "client_ip": request_context.client_ip,
        "user_agent": request_context.user_agent,
        "method": request.method,
        "path": request.url.path,
        "content_length": request.headers.get("content-length", ""),
    }
