from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.datasource import DataSourceProvider, get_data_source_provider
from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.domains.business_codes import PROJECT_CODE_SPEC, business_date_value
from app.domains.enums import PROJECT_STATUS_LABELS, ProjectStatus
from app.domains.projects import clean_field_display_name, make_result_code
from app.models.projects import (
    AnnotationItem as AnnotationItemModel,
    AnnotationResultOption as AnnotationResultOptionModel,
    DataSource as DataSourceModel,
    DataSourceFieldSnapshot as DataSourceFieldSnapshotModel,
    Project as ProjectModel,
    ProjectDisplayField as ProjectDisplayFieldModel,
)
from app.repositories.projects import ProjectRepository
from app.repositories.scene_categories import SceneCategoryRepository
from app.schemas.auth_users import ApplicationUserOption
from app.schemas.projects import (
    AnnotationItem,
    AnnotationItemPayload,
    AnnotationResultOption,
    AnnotationResultOptionPayload,
    DataSourceField,
    DataSourceOption,
    ProjectCreate,
    ProjectDataSource,
    ProjectDetail,
    ProjectDisplayField,
    ProjectDisplayFieldPayload,
    ProjectList,
    ProjectListItem,
    ProjectOption,
    ProjectUpdate,
)
from app.services.platform.audit_failures import AuditOperation, record_failure_operation
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.business_codes import BusinessCodeService
from app.services.project.audit import project_audit_target
from app.services.project.display_config import ProjectDataDisplayConfigService
from app.services.project.errors import project_integrity_constraint_name, project_integrity_message
from app.services.project.types import ProjectActor


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class ProjectService:
    def __init__(self, db: Session, data_source_provider: DataSourceProvider | None = None) -> None:
        self.db = db
        self.repo = ProjectRepository(db)
        self.data_source_provider = data_source_provider
        self.data_display_configs = ProjectDataDisplayConfigService()

    def list_data_sources(self) -> list[DataSourceOption]:
        return [
            DataSourceOption(**item)
            for item in self._data_source_provider().list_data_sources()
        ]

    def list_source_fields(
        self,
        source_identifier: str,
        connection_code: str | None = None,
    ) -> list[DataSourceField]:
        return [
            self._to_data_source_field(item)
            for item in self._data_source_provider(connection_code).list_fields(source_identifier)
        ]

    def list_project_source_fields(self, project_id: int) -> list[DataSourceField]:
        _project, data_source = self._require_project_with_data_source(project_id)
        try:
            return self.list_source_fields(
                data_source.source_identifier,
                data_source.connection_code,
            )
        except SceneMapError as exc:
            snapshots = self._snapshot_fields(data_source)
            if snapshots:
                logger.bind(
                    project_id=project_id,
                    data_source_id=data_source.id,
                    connection_code=data_source.connection_code,
                    source_identifier=data_source.source_identifier,
                    error_code=exc.code,
                ).warning("using data source field snapshot")
                return snapshots
            raise

    def list_projects(
        self,
        *,
        project_name: str | None,
        owner_name: str | None,
        created_by: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> ProjectList:
        if status and status not in (ProjectStatus.ENABLED.value, ProjectStatus.DISABLED.value):
            raise SceneMapError("INVALID_PARAM", "项目状态不在可选范围内")
        offset = max(page - 1, 0) * page_size
        projects, total = self.repo.list_projects(
            project_name=project_name,
            owner_name=owner_name,
            created_by=created_by,
            status=status,
            offset=offset,
            limit=page_size,
        )
        return ProjectList(items=[self._to_list_item(item) for item in projects], total=total)

    def list_project_options(self) -> list[ProjectOption]:
        return [
            ProjectOption(
                id=item.id,
                name=item.project_name,
                project_code=item.project_code,
                owner_name=item.owner_name,
                status=item.status,
            )
            for item in self.repo.list_enabled_projects()
        ]

    def get_project_detail(self, project_id: int) -> ProjectDetail:
        project, data_source = self._require_project_with_data_source(project_id)
        return self._to_detail(project, data_source)

    def create_project(
        self,
        payload: ProjectCreate,
        *,
        actor: ProjectActor,
        owner_candidates: list[ApplicationUserOption],
        request_context: AuditRequestContext | None = None,
    ) -> ProjectDetail:
        operation = AuditOperation(
            module_code="information.project",
            module_name="信息配置-项目信息",
            operation_code="project.create",
            operation_name="新增项目",
            operation_type="create",
            target_type="project",
        )
        project: ProjectModel | None = None
        try:
            source_fields = self._validate_project_payload(payload)
            owner = self._require_project_owner(payload, owner_candidates)
            if self.repo.get_project_by_name(payload.project_name):
                raise SceneMapError("DUPLICATE", "项目名称已存在，请使用其他名称")
            project = ProjectModel(
                project_code=self._next_project_code(),
                project_name=payload.project_name.strip(),
                owner_id=owner.external_uid,
                owner_name=owner.display_name,
                start_date=payload.start_date,
                end_date=payload.end_date,
                description=payload.description.strip(),
                status=ProjectStatus.ENABLED.value,
                is_deleted=False,
                created_by_id=actor.user_id,
                created_by=actor.display_name,
                updated_by_id=actor.user_id,
                updated_by=actor.display_name,
            )
            self.repo.add_project(project)
            data_source = self._upsert_config(project, payload, source_fields)
            self._record_project_audit(
                project,
                actor=actor,
                request_context=request_context,
                operation_code=operation.operation_code,
                operation_name=operation.operation_name,
                operation_type=operation.operation_type,
            )
            self.db.commit()
        except IntegrityError as exc:
            scene_exc = SceneMapError("DUPLICATE", project_integrity_message(exc))
            logger.bind(
                constraint=project_integrity_constraint_name(exc),
                detail=str(getattr(exc, "orig", exc)),
                operation_code=operation.operation_code,
                project_name=payload.project_name,
                project_code=project.project_code if project is not None else "",
            ).warning("project create integrity error")
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=scene_exc,
                target=project_audit_target(project=project, fallback_name=payload.project_name),
            )
            raise scene_exc from exc
        except SceneMapError as exc:
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=exc,
                target=project_audit_target(project=project, fallback_name=payload.project_name),
            )
            raise
        self.db.refresh(project)
        return self._to_detail(project, data_source)

    def update_project(
        self,
        project_id: int,
        payload: ProjectUpdate,
        *,
        actor: ProjectActor,
        owner_candidates: list[ApplicationUserOption],
        request_context: AuditRequestContext | None = None,
    ) -> ProjectDetail:
        operation = AuditOperation(
            module_code="information.project",
            module_name="信息配置-项目信息",
            operation_code="project.update",
            operation_name="编辑项目",
            operation_type="update",
            target_type="project",
        )
        project: ProjectModel | None = None
        try:
            project = self.repo.get_project(project_id)
            if project is None:
                raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
            existing_data_source = self.repo.get_data_source(project_id)
            source_fields = self._validate_project_payload(payload, existing_data_source)
            owner = self._require_project_owner(payload, owner_candidates)
            duplicate = self.repo.get_project_by_name(payload.project_name)
            if duplicate and duplicate.id != project_id:
                raise SceneMapError("DUPLICATE", "项目名称已存在，请使用其他名称")
            if existing_data_source is not None and self._is_project_update_noop(
                project, existing_data_source, payload, owner
            ):
                return self._to_detail(project, existing_data_source)
            project.project_name = payload.project_name.strip()
            project.owner_id = owner.external_uid
            project.owner_name = owner.display_name
            project.start_date = payload.start_date
            project.end_date = payload.end_date
            project.description = payload.description.strip()
            self._touch_project(project, actor)
            data_source = self._upsert_config(project, payload, source_fields)
            self._record_project_audit(
                project,
                actor=actor,
                request_context=request_context,
                operation_code=operation.operation_code,
                operation_name=operation.operation_name,
                operation_type=operation.operation_type,
            )
            self.db.commit()
        except IntegrityError as exc:
            scene_exc = SceneMapError("DUPLICATE", project_integrity_message(exc))
            logger.bind(
                constraint=project_integrity_constraint_name(exc),
                detail=str(getattr(exc, "orig", exc)),
                operation_code=operation.operation_code,
                project_id=project_id,
                project_name=payload.project_name,
            ).warning("project update integrity error")
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=scene_exc,
                target=project_audit_target(
                    project=project,
                    fallback_id=str(project_id),
                    fallback_name=payload.project_name,
                ),
            )
            raise scene_exc from exc
        except SceneMapError as exc:
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=exc,
                target=project_audit_target(
                    project=project,
                    fallback_id=str(project_id),
                    fallback_name=payload.project_name,
                ),
            )
            raise
        self.db.refresh(project)
        return self._to_detail(project, data_source)

    def set_project_status(
        self,
        project_id: int,
        status: ProjectStatus,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        operation_type = "enable" if status == ProjectStatus.ENABLED else "disable"
        operation = AuditOperation(
            module_code="information.project",
            module_name="信息配置-项目信息",
            operation_code=f"project.{operation_type}",
            operation_name=f"{PROJECT_STATUS_LABELS[status.value]}项目",
            operation_type=operation_type,
            target_type="project",
        )
        project: ProjectModel | None = None
        try:
            project = self.repo.get_project(project_id)
            if project is None:
                raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
            project.status = status.value
            self._touch_project(project, actor)
            self._record_project_audit(
                project,
                actor=actor,
                request_context=request_context,
                operation_code=operation.operation_code,
                operation_name=operation.operation_name,
                operation_type=operation.operation_type,
            )
            self.db.commit()
            return {"status": project.status, "status_label": PROJECT_STATUS_LABELS[project.status]}
        except SceneMapError as exc:
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=exc,
                target=project_audit_target(project=project, fallback_id=str(project_id)),
            )
            raise

    def delete_project(
        self,
        project_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, bool]:
        operation = AuditOperation(
            module_code="information.project",
            module_name="信息配置-项目信息",
            operation_code="project.delete",
            operation_name="删除项目",
            operation_type="delete",
            target_type="project",
        )
        project: ProjectModel | None = None
        try:
            project = self.repo.get_project(project_id)
            if project is None:
                raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
            if project.status != ProjectStatus.DISABLED.value:
                raise SceneMapError("INVALID_STATE", "仅停用项目允许删除")
            if SceneCategoryRepository(self.db).has_active_purpose_for_project(project_id):
                raise SceneMapError("INVALID_STATE", "项目存在场景分类引用，不允许删除，只能停用")
            project.is_deleted = True
            self._touch_project(project, actor)
            self._record_project_audit(
                project,
                actor=actor,
                request_context=request_context,
                operation_code=operation.operation_code,
                operation_name=operation.operation_name,
                operation_type=operation.operation_type,
            )
            self.db.commit()
            return {"deleted": True}
        except SceneMapError as exc:
            record_failure_operation(
                self.db,
                operation=operation,
                actor=actor,
                request_context=request_context,
                error=exc,
                target=project_audit_target(project=project, fallback_id=str(project_id)),
            )
            raise

    def _is_project_update_noop(
        self,
        project: ProjectModel,
        data_source: DataSourceModel,
        payload: ProjectUpdate,
        owner: ApplicationUserOption,
    ) -> bool:
        return self._project_existing_snapshot(project, data_source) == self._project_payload_snapshot(
            project,
            payload,
            owner,
        )

    def _project_payload_snapshot(
        self,
        project: ProjectModel,
        payload: ProjectUpdate,
        owner: ApplicationUserOption,
    ) -> dict:
        display_fields = [
            ProjectDisplayFieldModel(
                project_id=project.id,
                data_source_id=0,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                display_alias=clean_field_display_name(item.display_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.display_fields, start=1)
        ]
        annotation_items = [
            AnnotationItemModel(
                project_id=project.id,
                data_source_id=0,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                item_alias=clean_field_display_name(item.item_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.annotation_items, start=1)
        ]
        result_options = [
            AnnotationResultOptionModel(
                project_id=project.id,
                result_name=item.result_name.strip(),
                result_code=(item.result_code or make_result_code()).strip(),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.result_options, start=1)
        ]
        normalized_config = self.data_display_configs.normalize_payload(
            payload.data_display_config,
            display_fields=display_fields,
            result_options=result_options,
        )
        return {
            "project_name": payload.project_name.strip(),
            "owner_id": owner.external_uid,
            "owner_name": owner.display_name,
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat(),
            "description": payload.description.strip(),
            "data_source": {
                "connection_code": payload.data_source.connection_code.strip(),
                "source_name": payload.data_source.source_name.strip(),
                "source_identifier": payload.data_source.source_identifier.strip(),
                "description": payload.data_source.description.strip(),
            },
            "display_fields": self._display_field_snapshot(display_fields),
            "annotation_items": self._annotation_item_snapshot(annotation_items),
            "result_options": self._result_option_snapshot(result_options),
            "data_display_config": self._data_display_payload_snapshot(normalized_config),
        }

    def _project_existing_snapshot(
        self,
        project: ProjectModel,
        data_source: DataSourceModel,
    ) -> dict:
        display_fields = self.repo.list_display_fields(project.id)
        annotation_items = self.repo.list_annotation_items(project.id)
        result_options = self.repo.list_result_options(project.id)
        config = self.data_display_configs.to_schema(
            config=self.repo.get_data_display_config(project.id),
            coverage_conditions=self.repo.list_coverage_conditions(project.id),
            display_fields=display_fields,
            result_options=result_options,
        )
        return {
            "project_name": project.project_name,
            "owner_id": project.owner_id,
            "owner_name": project.owner_name,
            "start_date": project.start_date.isoformat(),
            "end_date": project.end_date.isoformat(),
            "description": project.description,
            "data_source": {
                "connection_code": data_source.connection_code,
                "source_name": data_source.source_name,
                "source_identifier": data_source.source_identifier,
                "description": data_source.description,
            },
            "display_fields": self._display_field_snapshot(display_fields),
            "annotation_items": self._annotation_item_snapshot(annotation_items),
            "result_options": self._result_option_snapshot(result_options),
            "data_display_config": {
                "display_modules": list(config.display_modules),
                "positive_result_codes": list(config.positive_result_codes),
                "coverage_conditions": [
                    {
                        "source_field_name": item.source_field_name,
                        "field_type": item.field_type,
                        "operator": item.operator,
                        "filter_value": item.filter_value,
                        "filter_value_end": item.filter_value_end,
                        "logic_relation": item.logic_relation,
                        "sort_order": item.sort_order,
                    }
                    for item in config.coverage_conditions
                ],
            },
        }

    @staticmethod
    def _display_field_snapshot(display_fields: list[ProjectDisplayFieldModel]) -> list[dict]:
        return [
            {
                "source_field_name": item.source_field_name,
                "field_type": item.field_type,
                "display_alias": clean_field_display_name(item.display_alias, item.source_field_name),
                "sort_order": index,
            }
            for index, item in enumerate(display_fields, start=1)
        ]

    @staticmethod
    def _annotation_item_snapshot(annotation_items: list[AnnotationItemModel]) -> list[dict]:
        return [
            {
                "source_field_name": item.source_field_name,
                "field_type": item.field_type,
                "item_alias": clean_field_display_name(item.item_alias, item.source_field_name),
                "sort_order": index,
            }
            for index, item in enumerate(annotation_items, start=1)
        ]

    @staticmethod
    def _result_option_snapshot(result_options: list[AnnotationResultOptionModel]) -> list[dict]:
        return [
            {
                "result_name": item.result_name,
                "result_code": item.result_code,
                "sort_order": index,
            }
            for index, item in enumerate(result_options, start=1)
        ]

    @staticmethod
    def _data_display_payload_snapshot(payload: ProjectDataDisplayConfigPayload) -> dict:
        return {
            "display_modules": list(payload.display_modules),
            "positive_result_codes": list(payload.positive_result_codes),
            "coverage_conditions": [
                {
                    "source_field_name": item.source_field_name,
                    "field_type": item.field_type,
                    "operator": item.operator,
                    "filter_value": item.filter_value,
                    "filter_value_end": item.filter_value_end,
                    "logic_relation": item.logic_relation,
                    "sort_order": item.sort_order,
                }
                for item in payload.coverage_conditions
            ],
        }

    def _record_project_audit(
        self,
        project: ProjectModel,
        *,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor: ProjectActor,
        request_context: AuditRequestContext | None,
    ) -> None:
        AuditLogService(self.db).record_project_operation(
            project,
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
        )

    def _data_source_provider(self, connection_code: str | None = None) -> DataSourceProvider:
        if self.data_source_provider is not None:
            return self.data_source_provider
        return get_data_source_provider(connection_code)

    def _require_project_owner(
        self,
        payload: ProjectCreate | ProjectUpdate,
        owner_candidates: list[ApplicationUserOption],
    ) -> ApplicationUserOption:
        owner_id = payload.owner_id.strip()
        if not owner_id:
            raise SceneMapError("INVALID_PARAM", "请选择来自认证中心应用用户列表的项目负责人")
        owner = next((item for item in owner_candidates if item.external_uid == owner_id), None)
        if owner is None:
            raise SceneMapError("INVALID_PARAM", "项目负责人不在当前应用用户列表内")
        return owner

    def _touch_project(self, project: ProjectModel, actor: ProjectActor) -> None:
        project.updated_by_id = actor.user_id
        project.updated_by = actor.display_name
        project.updated_at = utc_now()

    def _require_project_with_data_source(self, project_id: int) -> tuple[ProjectModel, DataSourceModel]:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        data_source = self.repo.get_data_source(project_id)
        if data_source is None:
            raise SceneMapError("CONFIG_MISSING", "项目依赖数据源不存在")
        return project, data_source

    def _next_project_code(self) -> str:
        business_date = datetime.now()
        scope_date = business_date_value(business_date)
        code_service = BusinessCodeService(self.db)
        for _ in range(3):
            project_code = code_service.next_project_code(business_date)
            if self.repo.get_project_by_code(project_code) is None:
                return project_code
            max_sequence = self.repo.max_project_code_sequence(scope_date)
            code_service.ensure_sequence_at_least(
                scope_type=PROJECT_CODE_SPEC.scope.value,
                scope_date=scope_date,
                parent_code="",
                minimum_value=max_sequence,
            )
            logger.bind(
                project_code=project_code,
                scope_date=scope_date,
                current_max_sequence=max_sequence,
            ).warning("project business code sequence lagged behind existing projects")
        raise SceneMapError("DUPLICATE", "项目业务编号流水异常，请检查数据库业务编号流水")

    def _upsert_config(
        self,
        project: ProjectModel,
        payload: ProjectCreate | ProjectUpdate,
        source_fields: list[DataSourceField],
    ) -> DataSourceModel:
        source = DataSourceModel(
            project_id=project.id,
            connection_code=payload.data_source.connection_code,
            source_name=payload.data_source.source_name.strip(),
            source_identifier=payload.data_source.source_identifier.strip(),
            description=payload.data_source.description.strip(),
            is_deleted=False,
        )
        source = self.repo.replace_data_source(project.id, source)
        self.repo.replace_field_snapshots(
            data_source_id=source.id,
            snapshots=self._to_field_snapshot_models(project.id, source.id, source_fields),
        )
        display_fields = [
            ProjectDisplayFieldModel(
                project_id=project.id,
                data_source_id=source.id,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                display_alias=clean_field_display_name(item.display_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.display_fields, start=1)
        ]
        annotation_items = [
            AnnotationItemModel(
                project_id=project.id,
                data_source_id=source.id,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                item_alias=clean_field_display_name(item.item_alias, item.source_field_name),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.annotation_items, start=1)
        ]
        result_options = [
            AnnotationResultOptionModel(
                project_id=project.id,
                result_name=item.result_name.strip(),
                result_code=(item.result_code or make_result_code()).strip(),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.result_options, start=1)
        ]
        self.repo.replace_children(
            project_id=project.id,
            data_source_id=source.id,
            display_fields=display_fields,
            annotation_items=annotation_items,
            result_options=result_options,
        )
        normalized_config = self.data_display_configs.normalize_payload(
            payload.data_display_config,
            display_fields=display_fields,
            result_options=result_options,
        )
        self.repo.replace_data_display_config(
            project_id=project.id,
            config=self.data_display_configs.to_config_model(normalized_config),
            coverage_conditions=self.data_display_configs.to_condition_models(normalized_config),
        )
        return source

    def _validate_project_payload(
        self,
        payload: ProjectCreate | ProjectUpdate,
        fallback_data_source: DataSourceModel | None = None,
    ) -> list[DataSourceField]:
        source_fields = self._resolve_source_fields(payload, fallback_data_source)
        known_fields = {item.source_field_name: item for item in source_fields}
        if not known_fields:
            raise SceneMapError("CONFIG_MISSING", "依赖数据源字段列表为空")
        self._validate_field_rows(payload.display_fields, known_fields, "任务列表展示字段")
        self._validate_field_rows(payload.annotation_items, known_fields, "标注项")
        result_names = [item.result_name.strip() for item in payload.result_options]
        duplicate_result_names = [name for name, count in Counter(result_names).items() if count > 1]
        if duplicate_result_names:
            raise SceneMapError("DUPLICATE", "标注结果不能重复")
        result_codes = [item.result_code.strip() for item in payload.result_options if item.result_code]
        duplicate_results = [code for code, count in Counter(result_codes).items() if count > 1]
        if duplicate_results:
            raise SceneMapError("DUPLICATE", "标注结果编码不能重复")
        return source_fields

    def _resolve_source_fields(
        self,
        payload: ProjectCreate | ProjectUpdate,
        fallback_data_source: DataSourceModel | None,
    ) -> list[DataSourceField]:
        try:
            return self.list_source_fields(
                payload.data_source.source_identifier,
                payload.data_source.connection_code,
            )
        except SceneMapError as exc:
            if (
                fallback_data_source is not None
                and fallback_data_source.connection_code == payload.data_source.connection_code.strip()
                and fallback_data_source.source_identifier == payload.data_source.source_identifier.strip()
            ):
                snapshots = self._snapshot_fields(fallback_data_source)
                if snapshots:
                    logger.bind(
                        data_source_id=fallback_data_source.id,
                        connection_code=fallback_data_source.connection_code,
                        source_identifier=fallback_data_source.source_identifier,
                        error_code=exc.code,
                    ).warning("validating project payload with data source field snapshot")
                    return snapshots
            raise

    def _snapshot_fields(self, data_source: DataSourceModel) -> list[DataSourceField]:
        return [
            DataSourceField(
                source_field_name=item.source_field_name,
                field_type=item.field_type,
                default_label=clean_field_display_name(item.default_label, item.source_field_name),
            )
            for item in self.repo.list_field_snapshots(data_source.id)
        ]

    def _to_field_snapshot_models(
        self,
        project_id: int,
        data_source_id: int,
        source_fields: list[DataSourceField],
    ) -> list[DataSourceFieldSnapshotModel]:
        return [
            DataSourceFieldSnapshotModel(
                project_id=project_id,
                data_source_id=data_source_id,
                source_field_name=item.source_field_name.strip(),
                field_type=item.field_type.strip(),
                default_label=clean_field_display_name(item.default_label, item.source_field_name)[:120],
                source_comment=(item.default_label or "").strip()[:500],
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(source_fields, start=1)
        ]

    def _to_data_source_field(self, item: dict) -> DataSourceField:
        source_field_name = str(item.get("source_field_name") or "").strip()
        field_type = str(item.get("field_type") or "").strip()
        default_label = clean_field_display_name(str(item.get("default_label") or ""), source_field_name)
        return DataSourceField(
            source_field_name=source_field_name,
            field_type=field_type,
            default_label=default_label,
        )

    def _validate_field_rows(
        self,
        rows: list[ProjectDisplayFieldPayload] | list[AnnotationItemPayload],
        known_fields: dict[str, DataSourceField],
        label: str,
    ) -> None:
        names = [item.source_field_name for item in rows]
        duplicate_names = [name for name, count in Counter(names).items() if count > 1]
        if duplicate_names:
            raise SceneMapError("DUPLICATE", f"{label}不能选择重复字段")
        missing = [name for name in names if name not in known_fields]
        if missing:
            raise SceneMapError("INVALID_PARAM", f"{label}包含不属于当前依赖数据源的字段")

    def _to_list_item(self, project: ProjectModel) -> ProjectListItem:
        data_source = self.repo.get_data_source(project.id)
        display_fields = self.repo.list_display_fields(project.id)
        result_options = self.repo.list_result_options(project.id)
        return ProjectListItem(
            id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            owner_id=project.owner_id,
            owner_name=project.owner_name,
            start_date=project.start_date,
            end_date=project.end_date,
            description=project.description,
            data_display_config=self.data_display_configs.to_schema(
                config=self.repo.get_data_display_config(project.id),
                coverage_conditions=self.repo.list_coverage_conditions(project.id),
                display_fields=display_fields,
                result_options=result_options,
            ),
            status=project.status,
            status_label=PROJECT_STATUS_LABELS.get(project.status, project.status),
            data_source_name=data_source.source_name if data_source else None,
            data_source_identifier=data_source.source_identifier if data_source else None,
            display_field_count=len(display_fields),
            annotation_item_count=len(self.repo.list_annotation_items(project.id)),
            result_option_count=len(result_options),
            created_by_id=project.created_by_id,
            created_by=project.created_by,
            created_at=project.created_at,
            updated_by_id=project.updated_by_id,
            updated_by=project.updated_by,
            updated_at=project.updated_at,
        )

    def _to_detail(self, project: ProjectModel, data_source: DataSourceModel) -> ProjectDetail:
        base = self._to_list_item(project).model_dump()
        display_fields = self.repo.list_display_fields(project.id)
        annotation_items = self.repo.list_annotation_items(project.id)
        result_options = self.repo.list_result_options(project.id)
        return ProjectDetail(
            **base,
            data_source=ProjectDataSource(
                id=data_source.id,
                connection_code=data_source.connection_code,
                source_name=data_source.source_name,
                source_identifier=data_source.source_identifier,
                description=data_source.description,
            ),
            display_fields=[
                ProjectDisplayField(
                    id=item.id,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    display_alias=clean_field_display_name(item.display_alias, item.source_field_name),
                    sort_order=item.sort_order,
                )
                for item in display_fields
            ],
            annotation_items=[
                AnnotationItem(
                    id=item.id,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    item_alias=clean_field_display_name(item.item_alias, item.source_field_name),
                    sort_order=item.sort_order,
                )
                for item in annotation_items
            ],
            result_options=[
                AnnotationResultOption(
                    id=item.id,
                    result_name=item.result_name,
                    result_code=item.result_code,
                    sort_order=item.sort_order,
                )
                for item in result_options
            ],
        )
