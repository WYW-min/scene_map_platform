from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.core.permission_guard import require_api_permission
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot
from app.db import get_db
from app.routers.v1.projects import actor_from_session, audit_context_from_request
from app.schemas.annotation import (
    AnnotationBatchCreate,
    AnnotationBatchPublishRequest,
    AnnotationBatchTaskTransferRequest,
    AnnotationQualityPackageRequest,
    AnnotationQualityRejectRequest,
    AnnotationSampleCountRequest,
    AnnotationTaskSaveRequest,
    AnnotationTaskTransferRequest,
)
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
    keyword: str | None = None,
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
        keyword=keyword,
        page=page,
        page_size=page_size,
        actor=actor_from_session(snapshot),
    )
    return api_response(data.model_dump())


@router.post("/batches/sample-count")
def sample_count(
    payload: AnnotationSampleCountRequest,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.sample_count")),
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
    data = AnnotationService(db).create_batch(
        payload,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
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
        sort_field=sort_field,
        sort_order=sort_order,
    )
    return api_response(data.model_dump())


@router.get("/batches/{batch_id}/assignment-summary")
def batch_assignment_summary(
    batch_id: int,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).assignment_summary(batch_id, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.post("/batches/{batch_id}/assignment-preview")
def batch_assignment_preview(
    batch_id: int,
    payload: AnnotationBatchPublishRequest,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.publish")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).assignment_preview(batch_id, payload, actor=actor_from_session(snapshot))
    return api_response(data.model_dump())


@router.post("/batches/{batch_id}/publish")
def publish_batch(
    batch_id: int,
    payload: AnnotationBatchPublishRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.publish")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).publish_batch(
            batch_id,
            payload,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/batches/{batch_id}/close")
def close_batch(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.close")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).close_batch(
            batch_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/batches/{batch_id}/delete")
def delete_batch(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.delete")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).delete_batch(
            batch_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/batches/{batch_id}/tasks/transfer")
def transfer_tasks(
    batch_id: int,
    payload: AnnotationBatchTaskTransferRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).transfer_tasks(
            batch_id,
            payload,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/batches/{batch_id}/complete-annotation")
def complete_annotation(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).complete_annotation(
            batch_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
        )
    )


@router.post("/batches/{batch_id}/quality/package")
def quality_package(
    batch_id: int,
    payload: AnnotationQualityPackageRequest,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.package")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).quality_package(batch_id, payload, actor=actor_from_session(snapshot))
    return api_response(data)


@router.post("/batches/{batch_id}/quality/save")
def quality_save(
    batch_id: int,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.quality.save")),
    db: Session = Depends(get_db),
) -> dict:
    return api_response(
        AnnotationService(db).quality_save(
            batch_id,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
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
    return api_response(
        AnnotationService(db).quality_reject(
            batch_id,
            payload,
            actor=actor_from_session(snapshot),
            request_context=audit_context_from_request(request),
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
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).save_task_annotation(
        task_id,
        payload,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(data.model_dump())


@router.post("/tasks/{task_id}/transfer")
def transfer_task(
    task_id: int,
    payload: AnnotationTaskTransferRequest,
    request: Request,
    snapshot: SessionSnapshot = Depends(require_api_permission("api.annotation.batch.tasks")),
    db: Session = Depends(get_db),
) -> dict:
    data = AnnotationService(db).transfer_task(
        task_id,
        payload,
        actor=actor_from_session(snapshot),
        request_context=audit_context_from_request(request),
    )
    return api_response(data.model_dump())
