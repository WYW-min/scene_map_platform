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
from app.routers.v1.request_helpers import actor_from_session, audit_context_from_request
from app.services.platform.audit_failures import AuditOperation, AuditTarget, run_with_failure_audit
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
def create_scene_category(
    payload: SceneCategoryCreate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.create")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).create_scene_category(
            payload,
            actor=actor,
            request_context=request_context,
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
def update_level_3(
    level_3_id: int,
    payload: SceneCategoryUpdate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.scene.update")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: SceneCategoryService(db).update_level_3(
            level_3_id,
            payload,
            actor=actor,
            request_context=request_context,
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
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    result = run_with_failure_audit(
        lambda: SceneCategoryService(db).commit_import(
            payload.import_batch_id,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code="scene.import",
            operation_name="批量导入场景分类",
            operation_type="import",
            target_type="scene_category_import",
        ),
        target=AuditTarget(target_id=payload.import_batch_id, target_code=payload.import_batch_id),
        actor=actor,
        request_context=request_context,
    )
    return api_response(result)
