from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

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
