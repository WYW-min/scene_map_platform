from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.adapters.datasource import DataSourceProvider, get_data_source_provider
from app.domains.standard_rules import (
    normalize_field_kind,
    normalize_logic_relation,
    validate_compare_value,
)
from app.core.exceptions import SceneMapError
from app.domains.enums import AnnotationBatchStatus, AnnotationConditionType, ProjectStatus
from app.models.annotation import (
    AnnotationBatch,
    AnnotationBatchCondition,
    AnnotationQualitySnapshot,
    AnnotationTaskResult,
    AnnotationTask,
    AnnotationTaskAssignment,
)
from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    Project,
    ProjectDisplayField,
)
from app.models.time import utc_now
from app.schemas.annotation import AnnotationConditionPayload
from app.services.annotation.read_models import AnnotationReadModels
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.business_codes import BusinessCodeService
from app.services.project import ProjectActor


def _annotation_field_kind(field_type: str) -> str:
    kind = normalize_field_kind(field_type)
    if kind == "numeric":
        return "decimal"
    if kind == "datetime":
        return "date"
    if kind == "boolean":
        return "bool"
    return "string"


class AnnotationContext:
    def __init__(self, db: Session, data_source_provider: DataSourceProvider | None = None) -> None:
        self.db = db
        self.code_service = BusinessCodeService(db)
        self._sample_provider = data_source_provider
        self.read = AnnotationReadModels(db)

    def sample_provider(self, connection_code: str | None = None) -> DataSourceProvider:
        if self._sample_provider is not None:
            return self._sample_provider
        return get_data_source_provider(connection_code)

    def require_project(self, project_id: int) -> Project:
        project = self.db.scalar(
            select(Project).where(Project.id == project_id, Project.is_deleted.is_(False))
        )
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        return project

    def require_enabled_project_with_data_source(
        self, project_id: int
    ) -> tuple[Project, DataSource]:
        project = self.require_project(project_id)
        if project.status != ProjectStatus.ENABLED.value:
            raise SceneMapError("INVALID_STATE", "仅启用项目允许创建标注批次")
        data_source = self.db.scalar(
            select(DataSource).where(
                DataSource.project_id == project.id, DataSource.is_deleted.is_(False)
            )
        )
        if data_source is None:
            raise SceneMapError("CONFIG_MISSING", "项目依赖数据源不存在")
        return project, data_source

    def normalize_sample_conditions(
        self,
        project_id: int,
        conditions: list[AnnotationConditionPayload],
        *,
        label: str = "筛选条件",
    ) -> list[AnnotationConditionPayload]:
        if not conditions:
            return []
        fields = self._list_display_fields(project_id)
        if not fields:
            raise SceneMapError(
                "CONFIG_MISSING", f"当前项目未配置任务列表展示字段，无法设置{label}"
            )
        field_by_name = {item.source_field_name: item for item in fields}
        normalized: list[AnnotationConditionPayload] = []
        for index, item in enumerate(conditions, start=1):
            field = field_by_name.get(item.source_field_name)
            if field is None:
                raise SceneMapError(
                    "INVALID_PARAM", f"第 {index} 条{label}：字段不属于当前项目展示字段"
                )
            try:
                value, value_end = validate_compare_value(
                    field_type=field.field_type,
                    operator=item.operator,
                    compare_value=item.filter_value,
                    compare_value_end=item.filter_value_end,
                )
                relation = normalize_logic_relation(item.logic_relation)
            except SceneMapError as exc:
                raise SceneMapError(
                    exc.code,
                    f"第 {index} 条{label}：{exc.message}",
                    data=exc.data,
                    status_code=exc.status_code,
                ) from exc
            normalized.append(
                AnnotationConditionPayload(
                    source_field_name=field.source_field_name,
                    field_type=_annotation_field_kind(field.field_type),
                    operator=item.operator.strip(),
                    filter_value=value,
                    filter_value_end=value_end,
                    logic_relation=relation or "and",
                    sort_order=index,
                )
            )
        return normalized

    def _list_display_fields(self, project_id: int) -> list[ProjectDisplayField]:
        return list(
            self.db.scalars(
                select(ProjectDisplayField)
                .where(
                    ProjectDisplayField.project_id == project_id,
                    ProjectDisplayField.is_deleted.is_(False),
                )
                .order_by(ProjectDisplayField.sort_order.asc(), ProjectDisplayField.id.asc())
            ).all()
        )

    def sample_snapshot_fields(self, project_id: int) -> list[str]:
        fields: list[str] = []
        for item in self._list_display_fields(project_id):
            if item.source_field_name not in fields:
                fields.append(item.source_field_name)
        annotation_items = self.db.scalars(
            select(AnnotationItem)
            .where(AnnotationItem.project_id == project_id, AnnotationItem.is_deleted.is_(False))
            .order_by(AnnotationItem.sort_order.asc(), AnnotationItem.id.asc())
        ).all()
        for item in annotation_items:
            if item.source_field_name not in fields:
                fields.append(item.source_field_name)
        return fields

    def require_batch(self, batch_id: int) -> AnnotationBatch:
        batch = self.db.get(AnnotationBatch, batch_id)
        if batch is None or batch.is_deleted:
            raise SceneMapError("NOT_FOUND", "标注批次不存在", status_code=404)
        return batch

    def require_task(self, task_id: int) -> AnnotationTask:
        task = self.db.get(AnnotationTask, task_id)
        if task is None or task.is_deleted:
            raise SceneMapError("NOT_FOUND", "标注任务不存在", status_code=404)
        return task

    def require_annotation_item(self, project_id: int, item_id: int) -> AnnotationItem:
        item = self.db.get(AnnotationItem, item_id)
        if item is None or item.project_id != project_id or item.is_deleted:
            raise SceneMapError("INVALID_PARAM", "标注项不属于当前项目")
        return item

    def require_result_option(self, project_id: int, option_id: int) -> AnnotationResultOption:
        option = self.db.get(AnnotationResultOption, option_id)
        if option is None or option.project_id != project_id or option.is_deleted:
            raise SceneMapError("INVALID_PARAM", "标注结果不属于当前项目")
        return option

    def require_task_version(self, task: AnnotationTask, version: int) -> None:
        if task.task_version != version:
            raise SceneMapError(
                "VERSION_CONFLICT",
                "标注任务已被他人更新，请刷新后重试",
                data={"task_id": task.id, "current_version": task.task_version},
            )

    def task_visibility_condition(
        self, batch: AnnotationBatch, actor: ProjectActor, *, scope: str = "all"
    ):
        if scope == "mine":
            return AnnotationTask.current_handler_id == actor.user_id
        if self.is_batch_owner_or_admin(batch, actor):
            return AnnotationTask.id.is_not(None)
        return AnnotationTask.current_handler_id == actor.user_id

    def require_task_visible(
        self, batch: AnnotationBatch, task: AnnotationTask, actor: ProjectActor
    ) -> None:
        if self.is_batch_owner_or_admin(batch, actor) or task.current_handler_id == actor.user_id:
            return
        raise SceneMapError("FORBIDDEN", "无权查看当前标注任务", status_code=403)

    def require_task_write_allowed(
        self, batch: AnnotationBatch, task: AnnotationTask, actor: ProjectActor
    ) -> None:
        self.require_task_visible(batch, task, actor)
        if batch.status == AnnotationBatchStatus.CLOSED.value:
            raise SceneMapError("INVALID_STATE", "已关闭批次不允许处理任务")

    def require_batch_owner_or_admin(self, batch: AnnotationBatch, actor: ProjectActor) -> None:
        if not self.is_batch_owner_or_admin(batch, actor):
            raise SceneMapError("FORBIDDEN", "仅批次创建人员或管理员可操作", status_code=403)

    def is_batch_owner_or_admin(self, batch: AnnotationBatch, actor: ProjectActor) -> bool:
        return batch.created_by_id == actor.user_id or self.is_admin(actor)

    def is_admin(self, actor: ProjectActor) -> bool:
        return "admin" in set(actor.role_codes)

    def touch_batch(
        self, batch: AnnotationBatch, actor: ProjectActor, now: datetime | None = None
    ) -> None:
        batch.updated_by_id = actor.user_id
        batch.updated_by = actor.display_name
        batch.updated_at = now or utc_now()

    def hard_delete_batch(self, batch_id: int) -> None:
        task_ids = list(
            self.db.scalars(
                select(AnnotationTask.id).where(AnnotationTask.batch_id == batch_id)
            ).all()
        )
        if task_ids:
            self.db.execute(
                delete(AnnotationTaskResult).where(AnnotationTaskResult.task_id.in_(task_ids))
            )
            self.db.execute(
                delete(AnnotationTaskAssignment).where(
                    AnnotationTaskAssignment.task_id.in_(task_ids)
                )
            )
        self.db.execute(
            delete(AnnotationQualitySnapshot).where(AnnotationQualitySnapshot.batch_id == batch_id)
        )
        self.db.execute(delete(AnnotationTask).where(AnnotationTask.batch_id == batch_id))
        self.db.execute(
            delete(AnnotationBatchCondition).where(AnnotationBatchCondition.batch_id == batch_id)
        )
        self.db.execute(delete(AnnotationBatch).where(AnnotationBatch.id == batch_id))

    def add_conditions(
        self,
        batch_id: int,
        condition_type: str,
        conditions: list[AnnotationConditionPayload],
    ) -> None:
        if condition_type == AnnotationConditionType.ASSIGNMENT.value:
            self.db.execute(
                delete(AnnotationBatchCondition).where(
                    AnnotationBatchCondition.batch_id == batch_id,
                    AnnotationBatchCondition.condition_type
                    == AnnotationConditionType.ASSIGNMENT.value,
                )
            )
        for index, item in enumerate(conditions, start=1):
            self.db.add(
                AnnotationBatchCondition(
                    batch_id=batch_id,
                    condition_type=condition_type,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    operator=item.operator,
                    filter_value=item.filter_value,
                    filter_value_end=item.filter_value_end,
                    logic_relation=item.logic_relation or "and",
                    sort_order=item.sort_order or index,
                )
            )

    def list_conditions(self, batch_id: int, condition_type: str) -> list[AnnotationBatchCondition]:
        return list(
            self.db.scalars(
                select(AnnotationBatchCondition)
                .where(
                    AnnotationBatchCondition.batch_id == batch_id,
                    AnnotationBatchCondition.condition_type == condition_type,
                )
                .order_by(
                    AnnotationBatchCondition.sort_order.asc(), AnnotationBatchCondition.id.asc()
                )
            ).all()
        )

    def list_batch_tasks(self, batch_id: int) -> list[AnnotationTask]:
        return list(
            self.db.scalars(
                select(AnnotationTask)
                .where(AnnotationTask.batch_id == batch_id, AnnotationTask.is_deleted.is_(False))
                .order_by(AnnotationTask.id.asc())
            ).all()
        )

    def assign_task(
        self,
        task: AnnotationTask,
        *,
        target_user_id: str,
        target_user_name: str,
        operation_type: str,
        actor: ProjectActor,
        now: datetime,
        bump_version: bool,
    ) -> None:
        self.db.add(
            AnnotationTaskAssignment(
                task_id=task.id,
                batch_id=task.batch_id,
                from_handler_id=task.current_handler_id,
                from_handler=task.current_handler,
                to_handler_id=target_user_id,
                to_handler=target_user_name,
                operation_type=operation_type,
                operated_by_id=actor.user_id,
                operated_by=actor.display_name,
                operated_at=now,
            )
        )
        task.current_handler_id = target_user_id
        task.current_handler = target_user_name
        task.updated_at = now
        if bump_version:
            task.task_version += 1

    def record_batch_audit(
        self,
        batch: AnnotationBatch,
        project: Project,
        *,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor: ProjectActor,
        request_context: AuditRequestContext | None,
        target_type: str = "annotation_batch",
        target_id: str | None = None,
        target_name: str | None = None,
    ) -> None:
        AuditLogService(self.db).record_operation(
            module_code="annotation.management",
            module_name="数据标注-标注管理",
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            target_type=target_type,
            target_id=target_id or str(batch.id or ""),
            target_code=batch.batch_code,
            target_name=target_name or batch.batch_name,
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
        )
