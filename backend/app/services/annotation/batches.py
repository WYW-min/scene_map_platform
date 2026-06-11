from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Any

from sqlalchemy import case, func, select

from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.domains.condition_matching import matches_condition_values
from app.domains.enums import (
    ANNOTATION_BATCH_STATUS_LABELS,
    AnnotationBatchStatus,
    AnnotationConditionType,
    AnnotationTaskAssignmentOperationType,
    AnnotationTaskStatus,
)
from app.models.annotation import AnnotationBatch, AnnotationTask
from app.models.time import utc_now
from app.schemas.annotation import (
    AnnotationBatchCreate,
    AnnotationBatchAssignmentSummary,
    AnnotationBatchAssignmentSummaryItem,
    AnnotationBatchAssignmentPreview,
    AnnotationBatchAssignmentPreviewItem,
    AnnotationBatchDetail,
    AnnotationBatchFilterOption,
    AnnotationBatchList,
    AnnotationBatchPublishAssignment,
    AnnotationBatchPublishRequest,
    AnnotationSampleCountRequest,
)
from app.services.annotation.context import AnnotationContext
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


@dataclass(frozen=True)
class AssignmentPlanItem:
    assignment_index: int
    assignment: AnnotationBatchPublishAssignment
    conditions: list[Any]
    matched_count: int
    assigned_tasks: list[AnnotationTask]
    remaining_count: int


@dataclass(frozen=True)
class AssignmentPlan:
    batch: AnnotationBatch
    task_total: int
    items: list[AssignmentPlanItem]
    remaining_tasks: list[AnnotationTask]


class AnnotationBatchService:
    def __init__(self, ctx: AnnotationContext) -> None:
        self.ctx = ctx

    def sample_count(self, payload: AnnotationSampleCountRequest) -> dict[str, int]:
        self._ensure_sample_limit(payload.limit_count)
        _, data_source = self.ctx.require_enabled_project_with_data_source(payload.project_id)
        conditions = self.ctx.normalize_sample_conditions(payload.project_id, payload.conditions)
        count = self.ctx.sample_provider(data_source.connection_code).matching_sample_count(
            data_source.source_identifier,
            conditions,
            limit=payload.limit_count,
        )
        return {"count": count}

    def create_batch(
        self,
        payload: AnnotationBatchCreate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationBatchDetail:
        self._ensure_sample_limit(payload.limit_count)
        project, data_source = self.ctx.require_enabled_project_with_data_source(payload.project_id)
        conditions = self.ctx.normalize_sample_conditions(project.id, payload.conditions)
        samples = self.ctx.sample_provider(data_source.connection_code).matching_samples(
            data_source.source_identifier,
            conditions,
            limit=payload.limit_count,
            fields=self.ctx.sample_snapshot_fields(project.id),
        )
        if not samples:
            raise SceneMapError("EMPTY_SAMPLE", "当前筛选条件未圈选到可标注样本")
        batch = AnnotationBatch(
            project_id=project.id,
            batch_code=self.ctx.code_service.next_annotation_batch_code(project.project_code),
            batch_name=payload.batch_name.strip(),
            description=payload.description.strip(),
            limit_count=payload.limit_count,
            status=AnnotationBatchStatus.UNPUBLISHED.value,
            task_total=len(samples),
            created_by_id=actor.user_id,
            created_by=actor.display_name,
            updated_by_id=actor.user_id,
            updated_by=actor.display_name,
        )
        self.ctx.db.add(batch)
        self.ctx.db.flush()
        self.ctx.add_conditions(batch.id, AnnotationConditionType.SAMPLE.value, conditions)
        for sample in samples:
            self.ctx.db.add(
                AnnotationTask(
                    batch_id=batch.id,
                    task_code=self.ctx.code_service.next_annotation_task_code(batch.batch_code),
                    source_type=data_source.connection_code,
                    source_name=data_source.source_name,
                    source_table=data_source.source_identifier,
                    source_sample_id=sample.source_sample_id,
                    sample_snapshot=sample.values,
                    prediction_result=sample.prediction_result,
                    prediction_method=sample.prediction_method,
                    predicted_level_2=sample.predicted_level_2,
                    predicted_level_3=sample.predicted_level_3,
                    current_handler_id=actor.user_id,
                    current_handler=actor.display_name,
                    status=AnnotationTaskStatus.UNANNOTATED.value,
                )
            )
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.batch.create",
            operation_name="新建标注批次",
            operation_type="create",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return self.get_batch_detail(batch.id, actor=actor)

    def _ensure_sample_limit(self, limit_count: int) -> None:
        max_sample_count = settings.annotation_sampling_max_sample_count
        if limit_count > max_sample_count:
            raise SceneMapError(
                "INVALID_PARAM",
                f"单次抽取条数不能超过 {max_sample_count}",
            )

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
        self.ctx.require_project(project_id)
        if status and status not in ANNOTATION_BATCH_STATUS_LABELS:
            raise SceneMapError("INVALID_PARAM", "批次状态不在可选范围内")
        normalized_scope = (scope or "all").strip().lower()
        if normalized_scope not in {"all", "mine"}:
            raise SceneMapError("INVALID_PARAM", "批次范围不在可选范围内")
        stmt = select(AnnotationBatch).where(
            AnnotationBatch.project_id == project_id, AnnotationBatch.is_deleted.is_(False)
        )
        count_stmt = (
            select(func.count())
            .select_from(AnnotationBatch)
            .where(AnnotationBatch.project_id == project_id, AnnotationBatch.is_deleted.is_(False))
        )
        if status:
            stmt = stmt.where(AnnotationBatch.status == status)
            count_stmt = count_stmt.where(AnnotationBatch.status == status)
        if normalized_scope == "mine":
            assigned_to_actor = (
                select(AnnotationTask.id)
                .where(
                    AnnotationTask.batch_id == AnnotationBatch.id,
                    AnnotationTask.current_handler_id == actor.user_id,
                    AnnotationTask.is_deleted.is_(False),
                )
                .exists()
            )
            mine_condition = (AnnotationBatch.created_by_id == actor.user_id) | assigned_to_actor
            stmt = stmt.where(mine_condition)
            count_stmt = count_stmt.where(mine_condition)
        if created_by:
            stmt = stmt.where(AnnotationBatch.created_by.like(f"%{created_by.strip()}%"))
            count_stmt = count_stmt.where(
                AnnotationBatch.created_by.like(f"%{created_by.strip()}%")
            )
        if updated_by:
            stmt = stmt.where(AnnotationBatch.updated_by.like(f"%{updated_by.strip()}%"))
            count_stmt = count_stmt.where(
                AnnotationBatch.updated_by.like(f"%{updated_by.strip()}%")
            )
        if keyword:
            clean = keyword.strip()
            stmt = stmt.where(
                (AnnotationBatch.batch_name.like(f"%{clean}%"))
                | (AnnotationBatch.batch_code.like(f"%{clean}%"))
            )
            count_stmt = count_stmt.where(
                (AnnotationBatch.batch_name.like(f"%{clean}%"))
                | (AnnotationBatch.batch_code.like(f"%{clean}%"))
            )
        offset = max(page - 1, 0) * page_size
        batches = list(
            self.ctx.db.scalars(
                stmt.order_by(AnnotationBatch.created_at.desc(), AnnotationBatch.id.desc())
                .offset(offset)
                .limit(page_size)
            ).all()
        )
        project = self.ctx.require_project(project_id)
        return AnnotationBatchList(
            items=[
                self.ctx.read.to_batch_list_item(batch, project, actor_user_id=actor.user_id)
                for batch in batches
            ],
            total=int(self.ctx.db.scalar(count_stmt) or 0),
            status_options=self._status_filter_options(project_id),
            created_by_options=self._person_filter_options(project_id, AnnotationBatch.created_by),
            updated_by_options=self._person_filter_options(project_id, AnnotationBatch.updated_by),
        )

    def _status_filter_options(self, project_id: int) -> list[AnnotationBatchFilterOption]:
        values = set(
            self.ctx.db.scalars(
                select(AnnotationBatch.status)
                .where(
                    AnnotationBatch.project_id == project_id, AnnotationBatch.is_deleted.is_(False)
                )
                .distinct()
            ).all()
        )
        return [
            AnnotationBatchFilterOption(value=status, label=label)
            for status, label in ANNOTATION_BATCH_STATUS_LABELS.items()
            if status in values
        ]

    def _person_filter_options(
        self, project_id: int, column: Any
    ) -> list[AnnotationBatchFilterOption]:
        names = self.ctx.db.scalars(
            select(column)
            .where(
                AnnotationBatch.project_id == project_id,
                AnnotationBatch.is_deleted.is_(False),
                column != "",
            )
            .distinct()
            .order_by(column.asc())
        ).all()
        return [AnnotationBatchFilterOption(value=name, label=name) for name in names if name]

    def get_batch_detail(self, batch_id: int, *, actor: ProjectActor) -> AnnotationBatchDetail:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        conditions = self.ctx.read.sample_conditions(batch.id, project.id)
        return AnnotationBatchDetail(
            **self.ctx.read.to_batch_list_item(
                batch, project, actor_user_id=actor.user_id
            ).model_dump(),
            conditions=conditions,
            task_summary=self.ctx.read.task_summary(batch.id),
        )

    def assignment_summary(
        self, batch_id: int, *, actor: ProjectActor
    ) -> AnnotationBatchAssignmentSummary:
        batch = self.ctx.require_batch(batch_id)
        self.ctx.require_project(batch.project_id)
        visibility = self.ctx.task_visibility_condition(batch, actor)
        rows = self.ctx.db.execute(
            select(
                AnnotationTask.current_handler_id,
                AnnotationTask.current_handler,
                func.count().label("assigned_count"),
                func.sum(
                    case(
                        (AnnotationTask.status == AnnotationTaskStatus.ANNOTATED.value, 1),
                        else_=0,
                    )
                ).label("annotated_count"),
            )
            .where(
                AnnotationTask.batch_id == batch.id,
                AnnotationTask.is_deleted.is_(False),
                visibility,
            )
            .group_by(AnnotationTask.current_handler_id, AnnotationTask.current_handler)
            .order_by(func.count().desc(), AnnotationTask.current_handler.asc())
        ).all()
        items = [
            AnnotationBatchAssignmentSummaryItem(
                handler_id=str(handler_id or ""),
                handler_name=str(handler_name or handler_id or "未分配"),
                assigned_count=int(assigned_count or 0),
                annotated_count=int(annotated_count or 0),
                progress=self._rate(int(annotated_count or 0), int(assigned_count or 0)),
            )
            for handler_id, handler_name, assigned_count, annotated_count in rows
        ]
        batch_summary = self.ctx.read.task_summary(batch.id)
        my_summary = self.ctx.read.task_summary(batch.id, handler_id=actor.user_id)
        task_total = batch_summary["total"]
        annotated_count = batch_summary["annotated"]
        return AnnotationBatchAssignmentSummary(
            batch_id=batch.id,
            batch_code=batch.batch_code,
            batch_name=batch.batch_name,
            task_total=task_total,
            annotated_count=annotated_count,
            progress=self._rate(annotated_count, task_total),
            my_task_total=my_summary["total"],
            my_annotated_count=my_summary["annotated"],
            my_progress=self._rate(my_summary["annotated"], my_summary["total"]),
            items=items,
        )

    def assignment_preview(
        self,
        batch_id: int,
        payload: AnnotationBatchPublishRequest,
        *,
        actor: ProjectActor,
    ) -> AnnotationBatchAssignmentPreview:
        plan = self._build_assignment_plan(batch_id, payload, actor=actor)
        return self._plan_preview(plan)

    @staticmethod
    def _rate(numerator: int, denominator: int) -> float:
        if denominator <= 0:
            return 0.0
        return round(numerator * 100 / denominator, 2)

    def publish_batch(
        self,
        batch_id: int,
        payload: AnnotationBatchPublishRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        plan = self._build_assignment_plan(batch_id, payload, actor=actor)
        batch = plan.batch
        project = self.ctx.require_project(batch.project_id)
        now = utc_now()
        for item in plan.items:
            for task in item.assigned_tasks:
                self.ctx.assign_task(
                    task,
                    target_user_id=item.assignment.target_user_id,
                    target_user_name=item.assignment.target_user_name,
                    operation_type=AnnotationTaskAssignmentOperationType.PUBLISH_ASSIGN.value,
                    actor=actor,
                    now=now,
                    bump_version=False,
                )
        default_user_id, default_user_name = self._default_assignee(batch, actor)
        for task in plan.remaining_tasks:
            self.ctx.assign_task(
                task,
                target_user_id=default_user_id,
                target_user_name=default_user_name,
                operation_type=AnnotationTaskAssignmentOperationType.PUBLISH_ASSIGN_DEFAULT.value,
                actor=actor,
                now=now,
                bump_version=False,
            )
        assignment_conditions = [condition for item in plan.items for condition in item.conditions]
        self.ctx.add_conditions(
            batch.id,
            AnnotationConditionType.ASSIGNMENT.value,
            assignment_conditions,
        )
        batch.status = AnnotationBatchStatus.IN_PROGRESS.value
        batch.published_by_id = actor.user_id
        batch.published_by = actor.display_name
        batch.published_at = now
        self.ctx.touch_batch(batch, actor, now)
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.batch.publish",
            operation_name="发布标注批次",
            operation_type="publish",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        explicit_assigned_count = sum(len(item.assigned_tasks) for item in plan.items)
        default_assigned_count = len(plan.remaining_tasks)
        return {
            "status": batch.status,
            "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status],
            "assigned_count": explicit_assigned_count + default_assigned_count,
            "explicit_assigned_count": explicit_assigned_count,
            "default_assigned_count": default_assigned_count,
            "default_assignee_id": default_user_id,
            "default_assignee_name": default_user_name,
            "remaining_count": 0,
        }

    def _build_assignment_plan(
        self,
        batch_id: int,
        payload: AnnotationBatchPublishRequest,
        *,
        actor: ProjectActor,
    ) -> AssignmentPlan:
        batch = self.ctx.require_batch(batch_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status != AnnotationBatchStatus.UNPUBLISHED.value:
            raise SceneMapError("INVALID_STATE", "仅未发布批次允许发布")
        if not payload.assignments:
            raise SceneMapError("INVALID_PARAM", "至少需要一条任务分配项")

        remaining_tasks = self.ctx.list_batch_tasks(batch.id)
        task_total = len(remaining_tasks)
        plan_items: list[AssignmentPlanItem] = []
        for index, assignment in enumerate(payload.assignments, start=1):
            conditions = self.ctx.normalize_sample_conditions(
                batch.project_id,
                assignment.conditions,
                label="任务分配条件",
            )
            candidates = [
                task
                for task in remaining_tasks
                if matches_condition_values(task.sample_snapshot, conditions)
            ]
            assigned_tasks = self._select_assignment_tasks(
                batch_id=batch.id,
                assignment_index=index,
                assignment=assignment,
                candidates=candidates,
            )
            assigned_ids = {task.id for task in assigned_tasks}
            remaining_tasks = [task for task in remaining_tasks if task.id not in assigned_ids]
            plan_items.append(
                AssignmentPlanItem(
                    assignment_index=index,
                    assignment=assignment,
                    conditions=conditions,
                    matched_count=len(candidates),
                    assigned_tasks=assigned_tasks,
                    remaining_count=len(remaining_tasks),
                )
            )
        return AssignmentPlan(
            batch=batch, task_total=task_total, items=plan_items, remaining_tasks=remaining_tasks
        )

    def _select_assignment_tasks(
        self,
        *,
        batch_id: int,
        assignment_index: int,
        assignment: AnnotationBatchPublishAssignment,
        candidates: list[AnnotationTask],
    ) -> list[AnnotationTask]:
        assign_count = min(len(candidates), assignment.assign_count)
        if assign_count <= 0:
            return []
        if assign_count >= len(candidates):
            return candidates
        seed = self._assignment_seed(batch_id, assignment_index, assignment)
        return random.Random(seed).sample(candidates, assign_count)

    @staticmethod
    def _assignment_seed(
        batch_id: int, assignment_index: int, assignment: AnnotationBatchPublishAssignment
    ) -> int:
        payload = {
            "batch_id": batch_id,
            "assignment_index": assignment_index,
            "target_user_id": assignment.target_user_id,
            "assign_count": assignment.assign_count,
            "conditions": [condition.model_dump() for condition in assignment.conditions],
        }
        digest = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return int(digest[:16], 16)

    @staticmethod
    def _default_assignee(batch: AnnotationBatch, actor: ProjectActor) -> tuple[str, str]:
        return batch.created_by_id or actor.user_id, batch.created_by or actor.display_name

    @staticmethod
    def _plan_preview(plan: AssignmentPlan) -> AnnotationBatchAssignmentPreview:
        assigned_count = sum(len(item.assigned_tasks) for item in plan.items)
        default_user_id = plan.batch.created_by_id
        default_user_name = plan.batch.created_by
        return AnnotationBatchAssignmentPreview(
            batch_id=plan.batch.id,
            task_total=plan.task_total,
            assigned_count=assigned_count,
            remaining_count=max(0, plan.task_total - assigned_count),
            default_assigned_count=len(plan.remaining_tasks),
            default_assignee_id=default_user_id,
            default_assignee_name=default_user_name,
            items=[
                AnnotationBatchAssignmentPreviewItem(
                    assignment_index=item.assignment_index,
                    target_user_id=item.assignment.target_user_id,
                    target_user_name=item.assignment.target_user_name,
                    expected_count=item.assignment.assign_count,
                    matched_count=item.matched_count,
                    assigned_count=len(item.assigned_tasks),
                    remaining_count=item.remaining_count,
                    insufficient=item.matched_count < item.assignment.assign_count,
                )
                for item in plan.items
            ],
        )

    def close_batch(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        if not self.ctx.is_batch_owner_or_admin(batch, actor):
            raise SceneMapError("FORBIDDEN", "不是自己创建的标注批次，无权限关闭", status_code=403)
        if batch.status != AnnotationBatchStatus.IN_PROGRESS.value:
            raise SceneMapError("INVALID_STATE", "仅进行中批次允许关闭")
        batch.status = AnnotationBatchStatus.CLOSED.value
        batch.closed_at = utc_now()
        self.ctx.touch_batch(batch, actor)
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.batch.close",
            operation_name="关闭标注批次",
            operation_type="close",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return {
            "status": batch.status,
            "status_label": ANNOTATION_BATCH_STATUS_LABELS[batch.status],
        }

    def delete_batch(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        if batch.status == AnnotationBatchStatus.UNPUBLISHED.value:
            self.ctx.hard_delete_batch(batch.id)
            self.ctx.record_batch_audit(
                batch,
                project,
                operation_code="annotation.batch.delete",
                operation_name="删除未发布标注批次",
                operation_type="delete",
                actor=actor,
                request_context=request_context,
            )
            self.ctx.db.commit()
            return {"deleted": True, "delete_mode": "hard"}
        if batch.status in {
            AnnotationBatchStatus.IN_PROGRESS.value,
            AnnotationBatchStatus.REJECTED.value,
        }:
            raise SceneMapError("INVALID_STATE", "进行中或已打回批次不可删除")
        if not self.ctx.is_admin(actor):
            raise SceneMapError("FORBIDDEN", "仅管理员可删除当前状态批次", status_code=403)
        batch.is_deleted = True
        self.ctx.touch_batch(batch, actor)
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.batch.delete",
            operation_name="删除标注批次",
            operation_type="delete",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return {"deleted": True, "delete_mode": "soft"}
