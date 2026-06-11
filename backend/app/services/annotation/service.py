from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.schemas.annotation import (
    AnnotationBatchCreate,
    AnnotationBatchAssignmentPreview,
    AnnotationBatchAssignmentSummary,
    AnnotationBatchDetail,
    AnnotationBatchList,
    AnnotationBatchPublishRequest,
    AnnotationBatchTaskTransferRequest,
    AnnotationOverview,
    AnnotationQualityPackageRequest,
    AnnotationQualityRejectRequest,
    AnnotationQualitySaveRequest,
    AnnotationSampleCountRequest,
    AnnotationTaskDetail,
    AnnotationTaskList,
    AnnotationTaskSaveRequest,
    AnnotationTaskTransferRequest,
)
from app.services.annotation.batches import AnnotationBatchService
from app.services.annotation.context import AnnotationContext
from app.services.annotation.overview import AnnotationOverviewService
from app.services.annotation.quality import AnnotationQualityService
from app.services.annotation.tasks import AnnotationTaskService
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


class AnnotationService:
    def __init__(self, db: Session) -> None:
        self.ctx = AnnotationContext(db)
        self.batches = AnnotationBatchService(self.ctx)
        self.tasks = AnnotationTaskService(self.ctx)
        self.quality = AnnotationQualityService(self.ctx)
        self.overviews = AnnotationOverviewService(self.ctx)

    def sample_count(self, payload: AnnotationSampleCountRequest) -> dict[str, int]:
        return self.batches.sample_count(payload)

    def create_batch(
        self,
        payload: AnnotationBatchCreate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationBatchDetail:
        return self.batches.create_batch(payload, actor=actor, request_context=request_context)

    def list_batches(
        self,
        *,
        project_id: int,
        status: str | None,
        created_by: str | None,
        updated_by: str | None,
        keyword: str | None,
        scope: str,
        page: int,
        page_size: int,
        actor: ProjectActor,
    ) -> AnnotationBatchList:
        return self.batches.list_batches(
            project_id=project_id,
            status=status,
            created_by=created_by,
            updated_by=updated_by,
            keyword=keyword,
            scope=scope,
            page=page,
            page_size=page_size,
            actor=actor,
        )

    def get_batch_detail(self, batch_id: int, *, actor: ProjectActor) -> AnnotationBatchDetail:
        return self.batches.get_batch_detail(batch_id, actor=actor)

    def assignment_summary(
        self, batch_id: int, *, actor: ProjectActor
    ) -> AnnotationBatchAssignmentSummary:
        return self.batches.assignment_summary(batch_id, actor=actor)

    def assignment_preview(
        self,
        batch_id: int,
        payload: AnnotationBatchPublishRequest,
        *,
        actor: ProjectActor,
    ) -> AnnotationBatchAssignmentPreview:
        return self.batches.assignment_preview(batch_id, payload, actor=actor)

    def list_tasks(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        page: int,
        page_size: int,
        scope: str = "all",
        sort_field: str | None = None,
        sort_order: str | None = None,
    ) -> AnnotationTaskList:
        return self.tasks.list_tasks(
            batch_id,
            actor=actor,
            page=page,
            page_size=page_size,
            scope=scope,
            sort_field=sort_field,
            sort_order=sort_order,
        )

    def get_task_detail(self, task_id: int, *, actor: ProjectActor) -> AnnotationTaskDetail:
        return self.tasks.get_task_detail(task_id, actor=actor)

    def publish_batch(
        self,
        batch_id: int,
        payload: AnnotationBatchPublishRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        return self.batches.publish_batch(
            batch_id, payload, actor=actor, request_context=request_context
        )

    def save_task_annotation(
        self,
        task_id: int,
        payload: AnnotationTaskSaveRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationTaskDetail:
        return self.tasks.save_task_annotation(
            task_id, payload, actor=actor, request_context=request_context
        )

    def transfer_task(
        self,
        task_id: int,
        payload: AnnotationTaskTransferRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationTaskDetail:
        return self.tasks.transfer_task(
            task_id, payload, actor=actor, request_context=request_context
        )

    def transfer_tasks(
        self,
        batch_id: int,
        payload: AnnotationBatchTaskTransferRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        return self.tasks.transfer_tasks(
            batch_id, payload, actor=actor, request_context=request_context
        )

    def complete_batch_annotation(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        return self.tasks.complete_batch_annotation(
            batch_id, actor=actor, request_context=request_context
        )

    def complete_assignment_annotation(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        return self.tasks.complete_assignment_annotation(
            batch_id, actor=actor, request_context=request_context
        )

    def close_batch(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        return self.batches.close_batch(batch_id, actor=actor, request_context=request_context)

    def delete_batch(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        return self.batches.delete_batch(batch_id, actor=actor, request_context=request_context)

    def quality_package(
        self,
        batch_id: int,
        payload: AnnotationQualityPackageRequest,
        *,
        actor: ProjectActor,
    ) -> dict[str, Any]:
        return self.quality.quality_package(batch_id, payload, actor=actor)

    def quality_package_count(
        self,
        batch_id: int,
        payload: AnnotationQualityPackageRequest,
        *,
        actor: ProjectActor,
    ) -> dict[str, Any]:
        return self.quality.quality_package_count(batch_id, payload, actor=actor)

    def quality_detail(self, batch_id: int, *, actor: ProjectActor) -> dict[str, Any]:
        return self.quality.quality_detail(batch_id, actor=actor)

    def quality_save(
        self,
        batch_id: int,
        payload: AnnotationQualitySaveRequest | None = None,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        return self.quality.quality_save(
            batch_id, payload, actor=actor, request_context=request_context
        )

    def quality_reject(
        self,
        batch_id: int,
        payload: AnnotationQualityRejectRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        return self.quality.quality_reject(
            batch_id, payload, actor=actor, request_context=request_context
        )

    def overview(self, project_id: int, *, actor: ProjectActor) -> AnnotationOverview:
        return self.overviews.overview(project_id, actor=actor)
