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
from app.schemas.standard_rules import (
    StandardRuleCreate,
    StandardRuleImportCommitRequest,
    StandardRuleImportValidateRequest,
    StandardRuleUpdate,
)
from app.services.platform.audit_failures import AuditOperation, AuditTarget, run_with_failure_audit
from app.services.standard_rule import StandardRuleService

router = APIRouter(prefix="/rules", tags=["standard-rules"])


@router.get(
    "/category-paths",
    dependencies=[Depends(require_api_permission("api.rule.category_paths"))],
)
def rule_category_paths(project_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in StandardRuleService(db).list_category_paths(project_id)]
    return api_response(items)


@router.get(
    "/field-candidates",
    dependencies=[Depends(require_api_permission("api.rule.field_candidates"))],
)
def rule_field_candidates(project_id: int, db: Session = Depends(get_db)) -> dict:
    items = [item.model_dump() for item in StandardRuleService(db).list_field_candidates(project_id)]
    return api_response(items)


@router.get("", dependencies=[Depends(require_api_permission("api.rule.list"))])
def rule_list(
    project_id: int | None = None,
    level_1_id: int | None = None,
    level_2_id: int | None = None,
    level_3_id: int | None = None,
    area: str | None = None,
    status: str | None = None,
    created_by: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
) -> dict:
    if project_id is None:
        raise SceneMapError("INVALID_PARAM", "标准规则列表必须指定项目")
    data = StandardRuleService(db).list_rules(
        project_id=project_id,
        level_1_id=level_1_id,
        level_2_id=level_2_id,
        level_3_id=level_3_id,
        area=area,
        status=status,
        created_by=created_by,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return api_response(data.model_dump())


@router.get("/import-template", dependencies=[Depends(require_api_permission("api.rule.import_template"))])
def import_template() -> Response:
    return Response(
        content=StandardRuleService.build_import_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="standard_rules_template.xlsx"'},
    )


@router.post("/import/validate", dependencies=[Depends(require_api_permission("api.rule.import_validate"))])
async def validate_import(request: Request, db: Session = Depends(get_db)) -> dict:
    service = StandardRuleService(db)
    content_type = request.headers.get("content-type", "")
    project_id_text = request.query_params.get("project_id", "").strip()
    if not project_id_text:
        raise SceneMapError("INVALID_PARAM", "请选择当前项目后再导入标准规则")
    try:
        project_id = int(project_id_text)
    except ValueError as exc:
        raise SceneMapError("INVALID_PARAM", "当前项目参数非法") from exc
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise SceneMapError("INVALID_PARAM", "请上传标准规则导入文件")
        result = service.validate_import_file(
            content=await file.read(),
            filename=file.filename or "",
            project_id=project_id,
        )
    else:
        payload = StandardRuleImportValidateRequest.model_validate(await request.json())
        result = service.validate_import(payload.rows, project_id=project_id)
    if not result["valid"]:
        return api_response(result, code="IMPORT_VALIDATION_ERROR", message="导入校验失败")
    return api_response(result)


@router.post("/import/commit")
def commit_import(
    payload: StandardRuleImportCommitRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.import_commit")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    result = run_with_failure_audit(
        lambda: StandardRuleService(db).commit_import(
            payload.import_batch_id,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="standard.rule",
            module_name="标准规则库",
            operation_code="rule.import",
            operation_name="批量导入标准规则",
            operation_type="import",
            target_type="standard_rule_import",
        ),
        target=AuditTarget(target_id=payload.import_batch_id, target_code=payload.import_batch_id),
        actor=actor,
        request_context=request_context,
    )
    return api_response(result)


@router.get("/{rule_id}", dependencies=[Depends(require_api_permission("api.rule.detail"))])
def rule_detail(rule_id: int, db: Session = Depends(get_db)) -> dict:
    return api_response(StandardRuleService(db).get_rule_detail(rule_id).model_dump())


@router.post("")
def create_rule(
    payload: StandardRuleCreate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.create")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: StandardRuleService(db).create_rule(
            payload,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="standard.rule",
            module_name="标准规则库",
            operation_code="rule.create",
            operation_name="新建标准规则",
            operation_type="create",
            target_type="standard_rule",
        ),
        target=AuditTarget(target_name=payload.rule_name, project_id=payload.project_id),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


@router.patch("/{rule_id}")
def update_rule(
    rule_id: int,
    payload: StandardRuleUpdate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.update")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    item = run_with_failure_audit(
        lambda: StandardRuleService(db).update_rule(
            rule_id,
            payload,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="standard.rule",
            module_name="标准规则库",
            operation_code="rule.update",
            operation_name="编辑标准规则",
            operation_type="update",
            target_type="standard_rule",
        ),
        target=AuditTarget(target_id=str(rule_id), target_name=payload.rule_name, project_id=payload.project_id),
        actor=actor,
        request_context=request_context,
    )
    return api_response(item.model_dump())


@router.post("/{rule_id}/publish")
def publish_rule(
    rule_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.publish")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: StandardRuleService(db).publish_rule(
                rule_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="standard.rule",
                module_name="标准规则库",
                operation_code="rule.publish",
                operation_name="发布标准规则",
                operation_type="publish",
                target_type="standard_rule",
            ),
            target=AuditTarget(target_id=str(rule_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/{rule_id}/offline")
def offline_rule(
    rule_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.offline")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: StandardRuleService(db).offline_rule(
                rule_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="standard.rule",
                module_name="标准规则库",
                operation_code="rule.offline",
                operation_name="下线标准规则",
                operation_type="offline",
                target_type="standard_rule",
            ),
            target=AuditTarget(target_id=str(rule_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/{rule_id}/delete")
def delete_rule(
    rule_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.rule.delete")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: StandardRuleService(db).delete_rule(
                rule_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="standard.rule",
                module_name="标准规则库",
                operation_code="rule.delete",
                operation_name="删除标准规则",
                operation_type="delete",
                target_type="standard_rule",
            ),
            target=AuditTarget(target_id=str(rule_id)),
            actor=actor,
            request_context=request_context,
        )
    )
