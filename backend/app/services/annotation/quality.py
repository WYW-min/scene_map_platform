from __future__ import annotations

import random
from typing import Any

from app.core.exceptions import SceneMapError
from app.domains.condition_matching import matches_condition_values
from app.domains.enums import ANNOTATION_BATCH_STATUS_LABELS, AnnotationBatchStatus, AnnotationTaskStatus
from app.models.time import utc_now
from app.schemas.annotation import AnnotationQualityPackageRequest, AnnotationQualityRejectRequest
from app.services.annotation.context import AnnotationContext
from app.services.audit_logs import AuditRequestContext
from app.services.projects import ProjectActor


class AnnotationQualityService:
    def __init__(self, ctx: AnnotationContext) -> None:
        self.ctx = ctx

    def quality_package(
        self,
        batch_id: int,
        payload: AnnotationQualityPackageRequest,
        *,
        actor: ProjectActor,
    ) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status != AnnotationBatchStatus.ANNOTATION_COMPLETED.value:
            raise SceneMapError("INVALID_STATE", "仅标注完成批次可生成质检包")
        candidates = [
            task
            for task in self.ctx.list_batch_tasks(batch.id)
            if task.status == AnnotationTaskStatus.ANNOTATED.value
            and matches_condition_values(task.sample_snapshot, payload.conditions)
        ]
        if len(candidates) > payload.count:
            tasks = random.sample(candidates, payload.count)
            tasks.sort(key=lambda item: item.id)
        else:
            tasks = candidates[: payload.count]
        return {
            "batch_status": batch.status,
            "items": [
                self.ctx.read.to_task_list_item(task, index + 1).model_dump()
                for index, task in enumerate(tasks)
            ],
            "total": len(tasks),
        }

    def quality_save(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status != AnnotationBatchStatus.ANNOTATION_COMPLETED.value:
            raise SceneMapError("INVALID_STATE", "仅标注完成批次可保存质检结果")
        batch.status = AnnotationBatchStatus.QUALITY_COMPLETED.value
        batch.quality_completed_at = utc_now()
        self.ctx.touch_batch(batch, actor)
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.quality.save",
            operation_name="保存质检结果",
            operation_type="quality",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return {"status": batch.status, "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status]}

    def quality_reject(
        self,
        batch_id: int,
        payload: AnnotationQualityRejectRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status != AnnotationBatchStatus.ANNOTATION_COMPLETED.value:
            raise SceneMapError("INVALID_STATE", "仅标注完成批次可质检打回")
        batch.status = AnnotationBatchStatus.REJECTED.value
        self.ctx.touch_batch(batch, actor)
        for task in self.ctx.list_batch_tasks(batch.id):
            records = self.ctx.read.current_records(task.id)
            if records:
                task.current_handler_id = records[0].annotated_by_id
                task.current_handler = records[0].annotated_by
                task.task_version += 1
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.quality.reject",
            operation_name="质检打回",
            operation_type="reject",
            actor=actor,
            request_context=request_context,
            target_name=payload.reason.strip() or batch.batch_name,
        )
        self.ctx.db.commit()
        return {"status": batch.status, "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status]}
