from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.schemas.scene_categories import (
    SceneCategoryCreate,
    SceneCategoryImportCommitRequest,
    SceneCategoryImportValidateRequest,
    SceneCategoryUpdate,
)
from app.services.audit_logs import AuditRequestContext
from app.services.projects import ProjectActor
from app.services.scene_categories import SceneCategoryService

router = APIRouter(prefix="/scene-categories", tags=["scene-categories"])


def actor_from_session(snapshot: SessionSnapshot) -> ProjectActor:
    user = snapshot.user
    user_id = str(
        user.get("uid")
        or user.get("user_uid")
        or user.get("user_id")
        or user.get("id")
        or ""
    ).strip()
    display_name = str(
        user.get("display_name") or user.get("real_name") or user.get("name") or user_id
    ).strip()
    if not user_id or not display_name:
        raise SceneMapError("AUTH_USER_MISSING", "当前登录用户信息不完整", status_code=401)
    role_codes = tuple(
        str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
        for item in snapshot.roles
        if str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
    )
    return ProjectActor(user_id=user_id, display_name=display_name[:80], role_codes=role_codes)


def audit_context_from_request(request: Request) -> AuditRequestContext:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    client_ip = forwarded_for
    if not client_ip and request.client is not None:
        client_ip = request.client.host
    return AuditRequestContext(
        request_id=request.headers.get("x-request-id") or request.headers.get("x-correlation-id") or "",
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent", ""),
    )


@router.get("", dependencies=[Depends(require_api_permission("api.scene.list"))])
def scene_category_list(
    project_id: int | None = None,
    level_1_name: str | None = None,
    level_2_name: str | None = None,
    level_3_name: str | None = None,
    created_by: str | None = None,
    area: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    data = SceneCategoryService(db).list_scene_categories(
        project_id=project_id,
        level_1_name=level_1_name,
        level_2_name=level_2_name,
        level_3_name=level_3_name,
        created_by=created_by,
        area=area,
    )
    return api_response(data.model_dump())


@router.get("/level-1", dependencies=[Depends(require_api_permission("api.scene.level_1"))])
def level_1_candidates(project_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in SceneCategoryService(db).list_level_1(project_id)]
    return api_response(items)


@router.get(
    "/level-1/{level_1_id}/level-2",
    dependencies=[Depends(require_api_permission("api.scene.level_2"))],
)
def level_2_candidates(level_1_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in SceneCategoryService(db).list_level_2(level_1_id)]
    return api_response(items)


@router.post("")
def create_scene_category(
    payload: SceneCategoryCreate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.create")),
    db: Session = Depends(get_db),
) -> dict:
    item = SceneCategoryService(db).create_scene_category(
        payload,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(item.model_dump())


@router.patch("/level-3/{level_3_id}")
def update_level_3(
    level_3_id: int,
    payload: SceneCategoryUpdate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.update")),
    db: Session = Depends(get_db),
) -> dict:
    item = SceneCategoryService(db).update_level_3(
        level_3_id,
        payload,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(item.model_dump())


@router.post("/level-3/{level_3_id}/delete")
def delete_level_3(
    level_3_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.delete")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        SceneCategoryService(db).delete_level_3(
            level_3_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.get(
    "/import-template",
    dependencies=[Depends(require_api_permission("api.scene.import_template"))],
)
def import_template() -> Response:
    content = SceneCategoryService.build_import_template()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="scene_categories_template.xlsx"'},
    )


@router.post(
    "/import/validate",
    dependencies=[Depends(require_api_permission("api.scene.import_validate"))],
)
async def validate_import(request: Request, db: Session = Depends(get_db)) -> dict:
    service = SceneCategoryService(db)
    content_type = request.headers.get("content-type", "")
    project_id_text = request.query_params.get("project_id", "").strip()
    if not project_id_text:
        raise SceneMapError("INVALID_PARAM", "请选择当前项目后再导入场景分类")
    try:
        project_id = int(project_id_text)
    except ValueError as exc:
        raise SceneMapError("INVALID_PARAM", "当前项目参数非法") from exc
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise SceneMapError("INVALID_PARAM", "请上传场景分类导入文件")
        result = service.validate_import_file(
            content=await file.read(),
            filename=file.filename or "",
            project_id=project_id,
        )
    else:
        payload = SceneCategoryImportValidateRequest.model_validate(await request.json())
        result = service.validate_import(payload.rows, project_id=project_id)
    if not result["valid"]:
        return api_response(result, code="IMPORT_VALIDATION_ERROR", message="导入校验失败")
    return api_response(result)


@router.post("/import/commit")
def commit_import(
    payload: SceneCategoryImportCommitRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.import_commit")),
    db: Session = Depends(get_db),
) -> dict:
    result = SceneCategoryService(db).commit_import(
        payload.import_batch_id,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(result)
