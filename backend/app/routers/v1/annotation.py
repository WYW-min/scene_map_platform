from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.routers.v1.request_helpers import actor_from_session, audit_context_from_request
from app.schemas.annotation import (
    AnnotationBatchCreate,
    AnnotationBatchPublishRequest,
    AnnotationBatchTaskTransferRequest,
    AnnotationQualityPackageRequest,
    AnnotationQualityRejectRequest,
    AnnotationQualitySaveRequest,
    AnnotationSampleCountRequest,
    AnnotationTaskSaveRequest,
    AnnotationTaskTransferRequest,
)
from app.services.platform.audit_failures import AuditOperation, AuditTarget, run_with_failure_audit
from app.services.annotation import AnnotationService

router = APIRouter(prefix="/annotation", tags=["annotation"])


@router.get("/overview")
def annotation_overview(
    project_id: int | None = None,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.overview")),
    db: Session = Depends(get_db),
) -> dict:
    if project_id is None:
        raise SceneMapError("INVALID_PARAM", "数据概览必须指定项目")
    data = AnnotationService(db).overview(project_id, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.get("/batches")
def batch_list(
    project_id: int | None = None,
    status: str | None = None,
    created_by: str | None = None,
    updated_by: str | None = None,
    keyword: str | None = None,
    scope: str = "all",
    page: int = 1,
    page_size: int = 20,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.list")),
    db: Session = Depends(get_db),
) -> dict:
    if project_id is None:
        raise SceneMapError("INVALID_PARAM", "标注批次列表必须指定项目")
    data = AnnotationService(db).list_batches(
        project_id=project_id,
        status=status,
        created_by=created_by,
        updated_by=updated_by,
        keyword=keyword,
        scope=scope,
        page=page,
        page_size=page_size,
        actor=actor_from_session(snapshot),
    )
    return api_response(data.model_dump())


@router.post("/batches/sample-count")
def sample_count(
    payload: AnnotationSampleCountRequest,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.batch.sample_count")
    ),
    db: Session = Depends(get_db),
) -> dict:
    del snapshot
    return api_response(AnnotationService(db).sample_count(payload))


@router.post("/batches")
def create_batch(
    payload: AnnotationBatchCreate,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.create")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    data = run_with_failure_audit(
        lambda: AnnotationService(db).create_batch(
            payload,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="annotation.management",
            module_name="数据标注-标注管理",
            operation_code="annotation.batch.create",
            operation_name="新建标注批次",
            operation_type="create",
            target_type="annotation_batch",
        ),
        target=AuditTarget(target_name=payload.batch_name, project_id=payload.project_id),
        actor=actor,
        request_context=request_context,
    )
    return api_response(data.model_dump())


@router.get("/batches/{batch_id}")
def batch_detail(
    batch_id: int,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.detail")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).get_batch_detail(batch_id, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.get("/batches/{batch_id}/tasks")
def batch_tasks(
    batch_id: int,
    page: int = 1,
    page_size: int = 20,
    scope: str = "all",
    sort_field: str | None = None,
    sort_order: str | None = None,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).list_tasks(
        batch_id,
        actor=actor_from_session(snapshot),
        page=page,
        page_size=page_size,
        scope=scope,
        sort_field=sort_field,
        sort_order=sort_order,
    )
    return api_response(data.model_dump())


@router.get("/batches/{batch_id}/assignment-summary")
def batch_assignment_summary(
    batch_id: int,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.batch.assignment_summary")
    ),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).assignment_summary(batch_id, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.post("/batches/{batch_id}/assignment-preview")
def batch_assignment_preview(
    batch_id: int,
    payload: AnnotationBatchPublishRequest,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.batch.assignment_preview")
    ),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).assignment_preview(
        batch_id, payload, actor=actor_from_session(snapshot)
    )
    return api_response(data.model_dump())


@router.post("/batches/{batch_id}/publish")
def publish_batch(
    batch_id: int,
    payload: AnnotationBatchPublishRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.publish")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).publish_batch(
                batch_id,
                payload,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.batch.publish",
                operation_name="发布标注批次",
                operation_type="publish",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/close")
def close_batch(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.close")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).close_batch(
                batch_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.batch.close",
                operation_name="关闭标注批次",
                operation_type="close",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/delete")
def delete_batch(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.delete")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).delete_batch(
                batch_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.batch.delete",
                operation_name="删除标注批次",
                operation_type="delete",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/tasks/transfer")
def transfer_tasks(
    batch_id: int,
    payload: AnnotationBatchTaskTransferRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.task.batch_transfer")
    ),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).transfer_tasks(
                batch_id,
                payload,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.tasks.transfer",
                operation_name="批量转交标注任务",
                operation_type="transfer",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/complete-annotation")
def complete_annotation(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.complete")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).complete_batch_annotation(
                batch_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.batch.complete",
                operation_name="标注完成",
                operation_type="complete",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/complete-assignment")
def complete_assignment_annotation(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.assignment.complete")
    ),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).complete_assignment_annotation(
                batch_id,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.assignment.complete",
                operation_name="个人标注完成",
                operation_type="complete",
                target_type="annotation_batch",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/quality/package")
def quality_package(
    batch_id: int,
    payload: AnnotationQualityPackageRequest,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.package")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).quality_package(
        batch_id, payload, actor=actor_from_session(snapshot)
    )
    return api_response(data)


@router.post("/batches/{batch_id}/quality/package-count")
def quality_package_count(
    batch_id: int,
    payload: AnnotationQualityPackageRequest,
    snapshot: SessionSnapshot = Depends(
        require_api_permission("api.annotation.quality.package_count")
    ),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).quality_package_count(
        batch_id, payload, actor=actor_from_session(snapshot)
    )
    return api_response(data)


@router.get("/batches/{batch_id}/quality/detail")
def quality_detail(
    batch_id: int,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.detail")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).quality_detail(batch_id, actor=actor_from_session(snapshot))
    return api_response(data)


@router.post("/batches/{batch_id}/quality/save")
def quality_save(
    batch_id: int,
    request: Request,
    payload: AnnotationQualitySaveRequest | None = Body(default=None),
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.save")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).quality_save(
                batch_id,
                payload,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.quality.save",
                operation_name="保存质检结果",
                operation_type="quality",
                target_type="annotation_quality",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.post("/batches/{batch_id}/quality/reject")
def quality_reject(
    batch_id: int,
    payload: AnnotationQualityRejectRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.reject")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    return api_response(
        run_with_failure_audit(
            lambda: AnnotationService(db).quality_reject(
                batch_id,
                payload,
                actor=actor,
                request_context=request_context,
            ),
            db=db,
            operation=AuditOperation(
                module_code="annotation.management",
                module_name="数据标注-标注管理",
                operation_code="annotation.quality.reject",
                operation_name="质检打回",
                operation_type="reject",
                target_type="annotation_quality",
            ),
            target=AuditTarget(target_id=str(batch_id)),
            actor=actor,
            request_context=request_context,
        )
    )


@router.get("/tasks/{task_id}")
def task_detail(
    task_id: int,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.task.detail")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).get_task_detail(task_id, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.post("/tasks/{task_id}/save-annotation")
def save_task_annotation(
    task_id: int,
    payload: AnnotationTaskSaveRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.task.save")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    data = run_with_failure_audit(
        lambda: AnnotationService(db).save_task_annotation(
            task_id,
            payload,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="annotation.management",
            module_name="数据标注-标注管理",
            operation_code="annotation.task.save",
            operation_name="保存标注任务",
            operation_type="annotate",
            target_type="annotation_task",
        ),
        target=AuditTarget(target_id=str(task_id)),
        actor=actor,
        request_context=request_context,
    )
    return api_response(data.model_dump())


@router.post("/tasks/{task_id}/transfer")
def transfer_task(
    task_id: int,
    payload: AnnotationTaskTransferRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.task.transfer")),
    db: Session = Depends(get_db),
) -> dict:
    actor = actor_from_session(snapshot)
    request_context = audit_context_from_request(request)
    data = run_with_failure_audit(
        lambda: AnnotationService(db).transfer_task(
            task_id,
            payload,
            actor=actor,
            request_context=request_context,
        ),
        db=db,
        operation=AuditOperation(
            module_code="annotation.management",
            module_name="数据标注-标注管理",
            operation_code="annotation.task.transfer",
            operation_name="转交标注任务",
            operation_type="transfer",
            target_type="annotation_task",
        ),
        target=AuditTarget(target_id=str(task_id)),
        actor=actor,
        request_context=request_context,
    )
    return api_response(data.model_dump())
