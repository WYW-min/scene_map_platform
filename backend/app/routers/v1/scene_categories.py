from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.schemas.scene_categories import (
    SceneCategoryCreate,
    SceneCategoryImportCommitRequest,
    SceneCategoryImportValidateRequest,
    SceneCategoryUpdate,
)
from app.services.scene_categories import scene_category_service

router = APIRouter(prefix="/scene-categories", tags=["scene-categories"])


@router.get("", dependencies=[Depends(require_api_permission("api.scene.list"))])
def scene_category_list(
    project_id: int | None = None,
    level_1_name: str | None = None,
    level_2_name: str | None = None,
    level_3_name: str | None = None,
    area: str | None = None,
) -> dict:
    data = scene_category_service.list_scene_categories(
        project_id=project_id,
        level_1_name=level_1_name,
        level_2_name=level_2_name,
        level_3_name=level_3_name,
        area=area,
    )
    return api_response(data.model_dump())


@router.get("/level-1", dependencies=[Depends(require_api_permission("api.scene.level_1"))])
def level_1_candidates(project_id: int) -> dict:
    items = [item.model_dump() for item in scene_category_service.list_level_1(project_id)]
    return api_response(items)


@router.get(
    "/level-1/{level_1_id}/level-2",
    dependencies=[Depends(require_api_permission("api.scene.level_2"))],
)
def level_2_candidates(level_1_id: int) -> dict:
    items = [item.model_dump() for item in scene_category_service.list_level_2(level_1_id)]
    return api_response(items)


@router.post("", dependencies=[Depends(require_api_permission("api.scene.create"))])
def create_scene_category(payload: SceneCategoryCreate) -> dict:
    item = scene_category_service.create_scene_category(payload)
    return api_response(item.model_dump())


@router.patch(
    "/level-3/{level_3_id}",
    dependencies=[Depends(require_api_permission("api.scene.update"))],
)
def update_level_3(level_3_id: int, payload: SceneCategoryUpdate) -> dict:
    item = scene_category_service.update_level_3(level_3_id, payload)
    return api_response(item.model_dump())


@router.post(
    "/level-3/{level_3_id}/delete",
    dependencies=[Depends(require_api_permission("api.scene.delete"))],
)
def delete_level_3(level_3_id: int) -> dict:
    return api_response(scene_category_service.delete_level_3(level_3_id))


@router.get(
    "/import-template",
    dependencies=[Depends(require_api_permission("api.scene.import_template"))],
)
def import_template() -> Response:
    content = (
        "\ufeffproject_id,level_1_name,level_1_definition,level_2_name,"
        "level_2_definition,level_3_name,level_3_definition,keywords,area,remark\n"
        "1,交易服务,交易链路相关场景,订单咨询,订单履约咨询,发票开具,"
        "识别用户咨询发票抬头和开票状态的表达,发票;开票,中国大陆,示例行\n"
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="scene_categories_template.csv"'},
    )


@router.post(
    "/import/validate",
    dependencies=[Depends(require_api_permission("api.scene.import_validate"))],
)
def validate_import(payload: SceneCategoryImportValidateRequest) -> dict:
    result = scene_category_service.validate_import(payload.rows)
    if not result["valid"]:
        return api_response(result, code="IMPORT_VALIDATION_ERROR", message="导入校验失败")
    return api_response(result)


@router.post(
    "/import/commit",
    dependencies=[Depends(require_api_permission("api.scene.import_commit"))],
)
def commit_import(payload: SceneCategoryImportCommitRequest) -> dict:
    result = scene_category_service.commit_import(payload.import_batch_id)
    return api_response(result)
