from __future__ import annotations

from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm.attributes import InstrumentedAttribute

from app.core.exceptions import SceneMapError
from app.domains.enums import (
    AnnotationBatchStatus,
    AnnotationTaskAssignmentOperationType,
    AnnotationTaskStatus,
)
from app.models.annotation import AnnotationTaskResult, AnnotationTask
from app.models.time import utc_now
from app.schemas.annotation import (
    AnnotationBatchTaskTransferRequest,
    AnnotationTaskDetail,
    AnnotationTaskList,
    AnnotationTaskSaveRequest,
    AnnotationTaskTransferRequest,
)
from app.services.annotation.context import AnnotationContext
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


ANNOTATION_ALLOWED_BATCH_STATUSES = {
    AnnotationBatchStatus.UNPUBLISHED.value,
    AnnotationBatchStatus.IN_PROGRESS.value,
    AnnotationBatchStatus.REJECTED.value,
}

TRANSFER_ALLOWED_BATCH_STATUSES = {
    AnnotationBatchStatus.IN_PROGRESS.value,
    AnnotationBatchStatus.REJECTED.value,
}

TASK_SORT_COLUMNS: dict[str, InstrumentedAttribute[str]] = {
    "task_code": AnnotationTask.task_code,
    "status": AnnotationTask.status,
    "current_handler": AnnotationTask.current_handler,
}


class AnnotationTaskService:
    def __init__(self, ctx: AnnotationContext) -> None:
        self.ctx = ctx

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
        normalized_scope = (scope or "all").strip().lower()
        if normalized_scope not in {"all", "mine"}:
            raise SceneMapError("INVALID_PARAM", "标注任务查看范围不在可选范围内")
        batch = self.ctx.require_batch(batch_id)
        visible_condition = self.ctx.task_visibility_condition(batch, actor, scope=normalized_scope)
        stmt = select(AnnotationTask).where(
            AnnotationTask.batch_id == batch.id,
            AnnotationTask.is_deleted.is_(False),
            visible_condition,
        )
        count_stmt = (
            select(func.count())
            .select_from(AnnotationTask)
            .where(
                AnnotationTask.batch_id == batch.id,
                AnnotationTask.is_deleted.is_(False),
                visible_condition,
            )
        )
        offset = max(page - 1, 0) * page_size
        tasks = list(
            self.ctx.db.scalars(
                stmt.order_by(*self._task_order_by(sort_field, sort_order))
                .offset(offset)
                .limit(page_size)
            ).all()
        )
        return AnnotationTaskList(
            items=[
                self.ctx.read.to_task_list_item(task, offset + index + 1)
                for index, task in enumerate(tasks)
            ],
            total=int(self.ctx.db.scalar(count_stmt) or 0),
            display_fields=self.ctx.read.display_field_dicts(batch.project_id),
        )

    def _task_order_by(self, sort_field: str | None, sort_order: str | None):
        if not sort_field:
            return (AnnotationTask.id.asc(),)
        column = TASK_SORT_COLUMNS.get(sort_field)
        if column is None:
            raise SceneMapError("INVALID_PARAM", "标注任务排序字段不在可选范围内")
        normalized_order = (sort_order or "asc").strip().lower()
        if normalized_order not in {"asc", "desc"}:
            raise SceneMapError("INVALID_PARAM", "标注任务排序方向不在可选范围内")
        ordered_column = column.desc() if normalized_order == "desc" else column.asc()
        return (ordered_column, AnnotationTask.id.asc())

    def get_task_detail(self, task_id: int, *, actor: ProjectActor) -> AnnotationTaskDetail:
        task = self.ctx.require_task(task_id)
        batch = self.ctx.require_batch(task.batch_id)
        self.ctx.require_task_visible(batch, task, actor)
        return self._task_detail(task, batch)

    def _task_detail(self, task: AnnotationTask, batch: Any) -> AnnotationTaskDetail:
        base = self.ctx.read.to_task_list_item(task, self._batch_row_index(task)).model_dump()
        return AnnotationTaskDetail(
            **base,
            annotation_items=self.ctx.read.annotation_item_dicts(batch.project_id),
            result_options=self.ctx.read.result_option_dicts(batch.project_id),
            current_results=[
                self.ctx.read.record_to_dict(item)
                for item in self.ctx.read.current_records(task.id)
            ],
        )

    def _batch_row_index(self, task: AnnotationTask) -> int:
        return int(
            self.ctx.db.scalar(
                select(func.count())
                .select_from(AnnotationTask)
                .where(
                    AnnotationTask.batch_id == task.batch_id,
                    AnnotationTask.is_deleted.is_(False),
                    AnnotationTask.id <= task.id,
                )
            )
            or 1
        )

    def save_task_annotation(
        self,
        task_id: int,
        payload: AnnotationTaskSaveRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationTaskDetail:
        task = self.ctx.require_task(task_id)
        batch = self.ctx.require_batch(task.batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_task_write_allowed(batch, task, actor)
        self.ctx.require_task_version(task, payload.task_version)
        if batch.status not in ANNOTATION_ALLOWED_BATCH_STATUSES:
            raise SceneMapError("INVALID_STATE", "当前批次状态不允许保存标注")
        self.ctx.db.execute(
            update(AnnotationTaskResult)
            .where(
                AnnotationTaskResult.task_id == task.id, AnnotationTaskResult.is_current.is_(True)
            )
            .values(is_current=False)
        )
        first_record_id: int | None = None
        for result in payload.results:
            item = self.ctx.require_annotation_item(batch.project_id, result.annotation_item_id)
            option = self.ctx.require_result_option(batch.project_id, result.result_option_id)
            record = AnnotationTaskResult(
                task_id=task.id,
                batch_id=batch.id,
                item_id=item.id,
                result_option_id=option.id,
                result_code=option.result_code,
                result_name=option.result_name,
                annotated_by_id=actor.user_id,
                annotated_by=actor.display_name,
                remark=result.remark.strip(),
                is_current=True,
            )
            self.ctx.db.add(record)
            self.ctx.db.flush()
            first_record_id = first_record_id or record.id
        task.status = AnnotationTaskStatus.ANNOTATED.value
        task.current_result_id = first_record_id
        task.task_version += 1
        task.updated_at = utc_now()
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.task.save",
            operation_name="保存标注任务",
            operation_type="annotate",
            actor=actor,
            request_context=request_context,
            target_id=str(task.id),
            target_name=task.source_sample_id,
        )
        self.ctx.db.commit()
        return self._task_detail(task, batch)

    def transfer_task(
        self,
        task_id: int,
        payload: AnnotationTaskTransferRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> AnnotationTaskDetail:
        task = self.ctx.require_task(task_id)
        batch = self.ctx.require_batch(task.batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_task_write_allowed(batch, task, actor)
        self.ctx.require_task_version(task, payload.task_version)
        if batch.status not in TRANSFER_ALLOWED_BATCH_STATUSES:
            raise SceneMapError("INVALID_STATE", "当前批次状态不允许转交标注任务")
        self.ctx.assign_task(
            task,
            target_user_id=payload.target_user_id,
            target_user_name=payload.target_user_name,
            operation_type=AnnotationTaskAssignmentOperationType.TRANSFER.value,
            actor=actor,
            now=utc_now(),
            bump_version=True,
        )
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.task.transfer",
            operation_name="转交标注任务",
            operation_type="transfer",
            actor=actor,
            request_context=request_context,
            target_id=str(task.id),
            target_name=task.source_sample_id,
        )
        self.ctx.db.commit()
        return self._task_detail(task, batch)

    def transfer_tasks(
        self,
        batch_id: int,
        payload: AnnotationBatchTaskTransferRequest,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        if batch.status not in TRANSFER_ALLOWED_BATCH_STATUSES:
            raise SceneMapError("INVALID_STATE", "当前批次状态不允许转交标注任务")
        tasks_by_id = {task.id: task for task in self.ctx.list_batch_tasks(batch.id)}
        conflicts: list[dict[str, Any]] = []
        for item in payload.tasks:
            task = tasks_by_id.get(item.task_id)
            if task is None:
                conflicts.append({"task_id": item.task_id, "reason": "任务不存在"})
                continue
            try:
                self.ctx.require_task_write_allowed(batch, task, actor)
                self.ctx.require_task_version(task, item.task_version)
            except SceneMapError as exc:
                conflicts.append({"task_id": item.task_id, "reason": exc.message})
        if conflicts:
            raise SceneMapError(
                "VERSION_CONFLICT", "批量转交存在任务冲突", data={"conflicts": conflicts}
            )
        now = utc_now()
        for item in payload.tasks:
            self.ctx.assign_task(
                tasks_by_id[item.task_id],
                target_user_id=payload.target_user_id,
                target_user_name=payload.target_user_name,
                operation_type=AnnotationTaskAssignmentOperationType.BATCH_TRANSFER.value,
                actor=actor,
                now=now,
                bump_version=True,
            )
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.tasks.transfer",
            operation_name="批量转交标注任务",
            operation_type="transfer",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return {"transferred_count": len(payload.tasks)}

    def complete_batch_annotation(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        project = self.ctx.require_project(batch.project_id)
        self.ctx.require_batch_owner_or_admin(batch, actor)
        not_done = self.ctx.db.scalar(
            select(func.count())
            .select_from(AnnotationTask)
            .where(
                AnnotationTask.batch_id == batch.id,
                AnnotationTask.is_deleted.is_(False),
                AnnotationTask.status != AnnotationTaskStatus.ANNOTATED.value,
            )
        )
        if int(not_done or 0) > 0:
            raise SceneMapError("INVALID_STATE", "仍有未完成标注任务，不能完成标注")
        batch.status = AnnotationBatchStatus.ANNOTATION_COMPLETED.value
        batch.completed_at = utc_now()
        self.ctx.touch_batch(batch, actor)
        self.ctx.record_batch_audit(
            batch,
            project,
            operation_code="annotation.batch.complete",
            operation_name="标注完成",
            operation_type="complete",
            actor=actor,
            request_context=request_context,
        )
        self.ctx.db.commit()
        return {"batch_completed": True, "status": batch.status}

    def complete_assignment_annotation(
        self,
        batch_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, Any]:
        batch = self.ctx.require_batch(batch_id)
        personal_not_done = self.ctx.db.scalar(
            select(func.count())
            .select_from(AnnotationTask)
            .where(
                AnnotationTask.batch_id == batch.id,
                AnnotationTask.current_handler_id == actor.user_id,
                AnnotationTask.is_deleted.is_(False),
                AnnotationTask.status != AnnotationTaskStatus.ANNOTATED.value,
            )
        )
        personal_total = self.ctx.db.scalar(
            select(func.count())
            .select_from(AnnotationTask)
            .where(
                AnnotationTask.batch_id == batch.id,
                AnnotationTask.current_handler_id == actor.user_id,
                AnnotationTask.is_deleted.is_(False),
            )
        )
        if int(personal_total or 0) <= 0:
            raise SceneMapError("FORBIDDEN", "当前用户没有分配的标注任务", status_code=403)
        if int(personal_not_done or 0) > 0:
            raise SceneMapError("INVALID_STATE", "当前处理人仍有未完成标注任务")
        return {"batch_completed": False, "status": batch.status}
