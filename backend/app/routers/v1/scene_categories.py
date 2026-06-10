from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.schemas.scene_categories import (
    SceneCategoryCreate,
    SceneCategoryUpdate,
)
from app.routers.v1.request_helpers import actor_from_session, audit_context_from_request
from app.services.platform.audit_failures import AuditOperation, AuditTarget, run_with_failure_audit
from app.services.file_assets import SceneImageUpload
from app.services.scene_category import SceneCategoryService

router = APIRouter(prefix="/scene-categories", tags=["scene-categories"])


def _scene_create_target_name(payload: SceneCategoryCreate) -> str:
    level_1 = payload.level_1.name or f"一级分类#{payload.level_1.id or ''}"
    level_2 = payload.level_2.name or f"二级分类#{payload.level_2.id or ''}"
    return f"{level_1}/{level_2}/{payload.level_3_name}"


@router.get("", dependencies=[Depends(require_api_permission("api.scene.list"))])
def scene_category_list(
    project_id: int | None = None,
    level_1_name: str | None = None,
    level_2_name: str | None = None,
    level_3_name: str | None = None,
    created_by: str | None = None,
    area: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 10,
    db: Session = Depends(get_db),
) -> dict:
    data = SceneCategoryService(db).list_scene_categories(
        project_id=project_id,
        level_1_name=level_1_name,
        level_2_name=level_2_name,
        level_3_name=level_3_name,
        created_by=created_by,
        area=area,
        status=status,
        page=page,
        page_size=page_size,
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
async def create_scene_category(
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.create")),
    db: Session = Depends(get_db),
) -> dict:
    payload, image_uploads = await _parse_scene_category_create_request(request)
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).create_scene_category(
            payload,
            actor=actor,
            request_context=request_context,
            image_uploads=image_uploads,
        ),
        db=db,
        operation=AuditOperation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code="scene.create",
            operation_name="新增场景分类",
            operation_type="create",
            target_type="scene_category_purpose",
        ),
        target=AuditTarget(
            target_name=_scene_create_target_name(payload),
            project_id=payload.project_id,
        ),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


@router.patch("/level-3/{level_3_id}")
async def update_level_3(
    level_3_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.update")),
    db: Session = Depends(get_db),
) -> dict:
    payload, image_uploads = await _parse_scene_category_update_request(request)
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).update_level_3(
            level_3_id,
            payload,
            actor=actor,
            request_context=request_context,
            image_uploads=image_uploads,
        ),
        db=db,
        operation=AuditOperation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code="scene.update",
            operation_name="编辑场景分类",
            operation_type="update",
            target_type="scene_category_purpose",
        ),
        target=AuditTarget(target_id=str(level_3_id), target_name=payload.level_3_name),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


@router.post("/level-3/{level_3_id}/online")
def online_level_3(
    level_3_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.online")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).online_level_3(
            level_3_id,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code="scene.online",
            operation_name="上线场景信息",
            operation_type="publish",
            target_type="scene_category_purpose",
        ),
        target=AuditTarget(target_id=str(level_3_id)),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


@router.post("/level-3/{level_3_id}/offline")
def offline_level_3(
    level_3_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.offline")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).offline_level_3(
            level_3_id,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code="scene.offline",
            operation_name="下线场景信息",
            operation_type="offline",
            target_type="scene_category_purpose",
        ),
        target=AuditTarget(target_id=str(level_3_id)),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


async def _parse_scene_category_create_request(
    request: Request,
) -> tuple[SceneCategoryCreate, list[SceneImageUpload]]:
    if _is_multipart_request(request):
        return await _parse_multipart_scene_payload(request, SceneCategoryCreate)
    return await _parse_json_scene_payload(request, SceneCategoryCreate), []


async def _parse_scene_category_update_request(
    request: Request,
) -> tuple[SceneCategoryUpdate, list[SceneImageUpload]]:
    if _is_multipart_request(request):
        return await _parse_multipart_scene_payload(request, SceneCategoryUpdate)
    return await _parse_json_scene_payload(request, SceneCategoryUpdate), []


def _is_multipart_request(request: Request) -> bool:
    content_type = request.headers.get("content-type", "").lower()
    return content_type.startswith("multipart/form-data")


async def _parse_json_scene_payload(
    request: Request,
    schema: type[SceneCategoryCreate] | type[SceneCategoryUpdate],
):
    try:
        data = await request.json()
    except Exception as exc:
        raise SceneMapError("INVALID_PARAM", "请求体格式错误") from exc
    return _validate_scene_payload(data, schema)


async def _parse_multipart_scene_payload(
    request: Request,
    schema: type[SceneCategoryCreate] | type[SceneCategoryUpdate],
):
    form = await request.form()
    raw_payload = form.get("payload")
    if not isinstance(raw_payload, str) or not raw_payload.strip():
        raise SceneMapError("INVALID_PARAM", "请提交场景分类表单数据")
    try:
        payload = schema.model_validate_json(raw_payload)
    except ValidationError as exc:
        raise SceneMapError("INVALID_PARAM", _validation_message(exc)) from exc
    image_uploads: list[SceneImageUpload] = []
    for item in form.getlist("images"):
        if not isinstance(item, UploadFile):
            raise SceneMapError("INVALID_PARAM", "场景图片字段格式不正确")
        image_uploads.append(
            SceneImageUpload(
                content=await item.read(),
                filename=item.filename or "",
                content_type=item.content_type or "",
            )
        )
    return payload, image_uploads


def _validate_scene_payload(
    data,
    schema: type[SceneCategoryCreate] | type[SceneCategoryUpdate],
):
    try:
        return schema.model_validate(data)
    except ValidationError as exc:
        raise SceneMapError("INVALID_PARAM", _validation_message(exc)) from exc


def _validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "请求参数不正确"
    first = errors[0]
    message = str(first.get("msg") or "请求参数不正确").replace("Value error, ", "")
    loc = ".".join(str(item) for item in first.get("loc", []) if item != "body")
    if loc:
        return f"{loc}：{message}"
    return message


@router.post("/level-3/{level_3_id}/delete")
def delete_level_3(
    level_3_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.delete")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: SceneCategoryService(db).delete_level_3(
                level_3_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="information.scene",
                module_name="信息配置-场景信息",
                operation_code="scene.delete",
                operation_name="删除场景分类",
                operation_type="delete",
                target_type="scene_category_purpose",
            ),
            target=AuditTarget(target_id=str(level_3_id)),
            actor=actor,
            request_context=request_context,
        )
    )
