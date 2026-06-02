from __future__ import annotations

import random
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app.core.exceptions import SceneMapError
from app.domains.condition_matching import matches_condition_values
from app.domains.enums import (
    ANNOTATION_BATCH_STATUS_LABELS,
    ANNOTATION_QUALITY_DECISION_LABELS,
    ANNOTATION_QUALITY_RESULT_LABELS,
    AnnotationBatchStatus,
    AnnotationQualityDecision,
    AnnotationQualityResult,
    AnnotationTaskStatus,
)
from app.models.annotation import AnnotationBatch, AnnotationQualitySnapshot, AnnotationTask
from app.models.time import utc_now
from app.schemas.annotation import (
    AnnotationQualityPackageRequest,
    AnnotationQualityRejectRequest,
    AnnotationQualitySaveRequest,
)
from app.services.annotation.context import AnnotationContext
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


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
        batch, candidates = self._quality_candidates(batch_id, payload, actor=actor)
        if len(candidates) > payload.count:
            tasks = random.sample(candidates, payload.count)
            tasks.sort(key=lambda item: item.id)
        else:
            tasks = candidates[: payload.count]
        return self._quality_package_from_tasks(batch, tasks)

    def _quality_package_from_tasks(
        self,
        batch: AnnotationBatch,
        tasks: list[AnnotationTask],
        *,
        decision_by_task_id: dict[int, str] | None = None,
    ) -> dict[str, Any]:
        decision_by_task_id = decision_by_task_id or {}
        records_by_task = self.ctx.read.current_record_lists_by_task([task.id for task in tasks])
        annotation_label_by_id = {
            item["id"]: item["item_alias"]
            for item in self.ctx.read.annotation_item_dicts(batch.project_id)
        }
        items: list[dict[str, Any]] = []
        for index, task in enumerate(tasks, start=1):
            item = self.ctx.read.to_task_list_item(task, index).model_dump()
            annotation_results = []
            for record in records_by_task.get(task.id, []):
                result = self.ctx.read.record_to_dict(record)
                result["annotation_item_label"] = annotation_label_by_id.get(
                    record.item_id,
                    f"标注项#{record.item_id}",
                )
                annotation_results.append(result)
            item["annotation_results"] = annotation_results
            decision = decision_by_task_id.get(task.id, "")
            item["quality_decision"] = decision
            item["quality_decision_label"] = ANNOTATION_QUALITY_DECISION_LABELS.get(
                decision,
                "待定",
            )
            items.append(item)
        package_total = len(tasks)
        pass_count = sum(
            1 for item in items if item["quality_decision"] == AnnotationQualityDecision.PASS.value
        )
        fail_count = sum(
            1 for item in items if item["quality_decision"] == AnnotationQualityDecision.FAIL.value
        )
        return {
            "batch_id": batch.id,
            "batch_code": batch.batch_code,
            "batch_status": batch.status,
            "display_fields": self.ctx.read.display_field_dicts(batch.project_id),
            "items": items,
            "total": package_total,
            "quality_pass_rate": (
                round(pass_count * 100 / package_total, 1) if package_total else 0.0
            ),
            "reviewed_count": pass_count + fail_count,
            "pass_count": pass_count,
            "fail_count": fail_count,
        }

    def quality_package_count(
        self,
        batch_id: int,
        payload: AnnotationQualityPackageRequest,
        *,
        actor: ProjectActor,
    ) -> dict[str, Any]:
        batch, candidates = self._quality_candidates(batch_id, payload, actor=actor)
        return {
            "batch_id": batch.id,
            "batch_code": batch.batch_code,
            "matched_count": len(candidates),
            "requested_count": payload.count,
            "expected_count": min(len(candidates), payload.count),
        }

    def _quality_candidates(
        self,
        batch_id: int,
        payload: AnnotationQualityPackageRequest,
        *,
        actor: ProjectActor,
    ):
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
        return batch, candidates

    def quality_save(
        self,
        batch_id: int,
        payload: AnnotationQualitySaveRequest | None = None,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status != AnnotationBatchStatus.ANNOTATION_COMPLETED.value:
            raise SceneMapError("INVALID_STATE", "仅标注完成批次可保存质检结果")
        remark = (payload.remark if payload else "").strip()
        self._record_quality_snapshot(
            batch,
            reviews=payload.reviews if payload else [],
            quality_result=AnnotationQualityResult.PASSED.value,
            remark=remark,
            actor=actor,
        )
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
            target_type="annotation_quality",
            target_name=remark or batch.batch_name,
        )
        self.ctx.db.commit()
        return {
            "status": batch.status,
            "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status],
        }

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
        batch.completed_at = None
        remark = (payload.reason.strip() or payload.remark.strip())
        self._record_quality_snapshot(
            batch,
            reviews=payload.reviews,
            quality_result=AnnotationQualityResult.REJECTED.value,
            remark=remark,
            actor=actor,
        )
        self.ctx.touch_batch(batch, actor)
        for task in self.ctx.list_batch_tasks(batch.id):
            records = self.ctx.read.current_records(task.id)
            if records:
                task.current_handler_id = records[0].annotated_by_id
                task.current_handler = records[0].annotated_by
            task.status = AnnotationTaskStatus.REJECTED.value
            task.task_version += 1
            task.updated_at = utc_now()
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.quality.reject",
            operation_name="质检打回",
            operation_type="reject",
            actor=actor,
            request_context=request_context,
            target_type="annotation_quality",
            target_name=remark or batch.batch_name,
        )
        self.ctx.db.commit()
        return {
            "status": batch.status,
            "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status],
        }

    def quality_detail(self, batch_id: int, *, actor: ProjectActor) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        self.ctx.require_project(batch.project_id)
        snapshot = self.ctx.db.scalar(
            select(AnnotationQualitySnapshot)
            .where(AnnotationQualitySnapshot.batch_id == batch.id)
            .order_by(AnnotationQualitySnapshot.id.desc())
        )
        if snapshot is None:
            raise SceneMapError("NOT_FOUND", "质检结果不存在", status_code=404)
        return self._snapshot_to_detail(snapshot)

    def _record_quality_snapshot(
        self,
        batch: AnnotationBatch,
        *,
        reviews,
        quality_result: str,
        remark: str,
        actor: ProjectActor,
    ) -> None:
        review_task_ids: list[int] = []
        decision_by_task_id: dict[int, str] = {}
        for review in reviews:
            task_id = int(review.task_id)
            if task_id <= 0 or task_id in decision_by_task_id:
                continue
            decision = self._normalize_quality_decision(review.decision)
            review_task_ids.append(task_id)
            decision_by_task_id[task_id] = decision

        tasks = self._tasks_by_ids(batch.id, review_task_ids)
        package = self._quality_package_from_tasks(
            batch,
            tasks,
            decision_by_task_id=decision_by_task_id,
        )
        self.ctx.db.add(
            AnnotationQualitySnapshot(
                batch_id=batch.id,
                batch_code=batch.batch_code,
                quality_result=quality_result,
                package_total=package["total"],
                reviewed_count=package["reviewed_count"],
                pass_count=package["pass_count"],
                fail_count=package["fail_count"],
                pass_rate=package["quality_pass_rate"],
                remark=remark,
                display_fields=jsonable_encoder(package["display_fields"]),
                items=jsonable_encoder(package["items"]),
                operated_by_id=actor.user_id,
                operated_by=actor.display_name,
                operated_at=utc_now(),
            )
        )

    def _tasks_by_ids(self, batch_id: int, task_ids: list[int]) -> list[AnnotationTask]:
        if not task_ids:
            return []
        task_by_id = {
            task.id: task
            for task in self.ctx.db.scalars(
                select(AnnotationTask).where(
                    AnnotationTask.batch_id == batch_id,
                    AnnotationTask.id.in_(task_ids),
                    AnnotationTask.is_deleted.is_(False),
                )
            ).all()
        }
        return [task_by_id[task_id] for task_id in task_ids if task_id in task_by_id]

    def _normalize_quality_decision(self, decision: str) -> str:
        value = (decision or "").strip()
        if value in {
            AnnotationQualityDecision.PASS.value,
            AnnotationQualityDecision.FAIL.value,
            AnnotationQualityDecision.PENDING.value,
        }:
            return "" if value == AnnotationQualityDecision.PENDING.value else value
        return ""

    def _snapshot_to_detail(self, snapshot: AnnotationQualitySnapshot) -> dict[str, Any]:
        return {
            "id": snapshot.id,
            "batch_id": snapshot.batch_id,
            "batch_code": snapshot.batch_code,
            "batch_status": AnnotationBatchStatus.QUALITY_COMPLETED.value
            if snapshot.quality_result == AnnotationQualityResult.PASSED.value
            else AnnotationBatchStatus.REJECTED.value,
            "quality_result": snapshot.quality_result,
            "quality_result_label": ANNOTATION_QUALITY_RESULT_LABELS.get(
                snapshot.quality_result,
                snapshot.quality_result,
            ),
            "display_fields": snapshot.display_fields,
            "items": snapshot.items,
            "total": snapshot.package_total,
            "reviewed_count": snapshot.reviewed_count,
            "pass_count": snapshot.pass_count,
            "fail_count": snapshot.fail_count,
            "quality_pass_rate": snapshot.pass_rate,
            "remark": snapshot.remark,
            "operated_by_id": snapshot.operated_by_id,
            "operated_by": snapshot.operated_by,
            "operated_at": snapshot.operated_at,
        }
