from __future__ import annotations

from collections import Counter
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.datasource import DataSourceProvider, get_data_source_provider
from app.core.exceptions import SceneMapError
from app.core.logging import logger
from app.domains.enums import PROJECT_STATUS_LABELS, ProjectStatus
from app.domains.projects import make_project_code, make_result_code
from app.models.projects import (
    AnnotationItem as AnnotationItemModel,
    AnnotationResultOption as AnnotationResultOptionModel,
    DataSource as DataSourceModel,
    DataSourceFieldSnapshot as DataSourceFieldSnapshotModel,
    Project as ProjectModel,
    ProjectDisplayField as ProjectDisplayFieldModel,
)
from app.repositories.projects import ProjectRepository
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


class ProjectService:
    def __init__(self, db: Session, data_source_provider: DataSourceProvider | None = None) -> None:
        self.db = db
        self.repo = ProjectRepository(db)
        self.data_source_provider = data_source_provider or get_data_source_provider()

    def list_data_sources(self) -> list[DataSourceOption]:
        return [DataSourceOption(**item) for item in self.data_source_provider.list_data_sources()]

    def list_source_fields(self, source_identifier: str) -> list[DataSourceField]:
        return [DataSourceField(**item) for item in self.data_source_provider.list_fields(source_identifier)]

    def list_project_source_fields(self, project_id: int) -> list[DataSourceField]:
        _project, data_source = self._require_project_with_data_source(project_id)
        try:
            return self.list_source_fields(data_source.source_table)
        except SceneMapError as exc:
            snapshots = self._snapshot_fields(data_source)
            if snapshots:
                logger.bind(
                    project_id=project_id,
                    data_source_id=data_source.id,
                    source_table=data_source.source_table,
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
            ProjectOption(id=item.id, name=item.project_name, owner_name=item.owner_name, status=item.status)
            for item in self.repo.list_enabled_projects()
        ]

    def get_project_detail(self, project_id: int) -> ProjectDetail:
        project, data_source = self._require_project_with_data_source(project_id)
        return self._to_detail(project, data_source)

    def create_project(self, payload: ProjectCreate) -> ProjectDetail:
        source_fields = self._validate_project_payload(payload)
        if self.repo.get_project_by_name(payload.project_name):
            raise SceneMapError("DUPLICATE", "项目名称已存在，请使用其他名称")
        project = ProjectModel(
            project_code=make_project_code(),
            project_name=payload.project_name.strip(),
            owner_id=payload.owner_id.strip(),
            owner_name=payload.owner_name.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            description=payload.description.strip(),
            status=ProjectStatus.ENABLED.value,
            is_deleted=False,
            created_by="system",
            updated_by="system",
        )
        try:
            self.repo.add_project(project)
            project.project_code = make_project_code(project.id)
            data_source = self._upsert_config(project, payload, source_fields)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "项目名称或配置项重复") from exc
        self.db.refresh(project)
        return self._to_detail(project, data_source)

    def update_project(self, project_id: int, payload: ProjectUpdate) -> ProjectDetail:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        existing_data_source = self.repo.get_data_source(project_id)
        source_fields = self._validate_project_payload(payload, existing_data_source)
        duplicate = self.repo.get_project_by_name(payload.project_name)
        if duplicate and duplicate.id != project_id:
            raise SceneMapError("DUPLICATE", "项目名称已存在，请使用其他名称")
        project.project_name = payload.project_name.strip()
        project.owner_id = payload.owner_id.strip()
        project.owner_name = payload.owner_name.strip()
        project.start_date = payload.start_date
        project.end_date = payload.end_date
        project.description = payload.description.strip()
        project.updated_by = "system"
        project.updated_at = datetime.utcnow()
        try:
            data_source = self._upsert_config(project, payload, source_fields)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "项目名称或配置项重复") from exc
        self.db.refresh(project)
        return self._to_detail(project, data_source)

    def set_project_status(self, project_id: int, status: ProjectStatus) -> dict[str, str]:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        project.status = status.value
        project.updated_at = datetime.utcnow()
        self.db.commit()
        return {"status": project.status, "status_label": PROJECT_STATUS_LABELS[project.status]}

    def delete_project(self, project_id: int) -> dict[str, bool]:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        if project.status != ProjectStatus.DISABLED.value:
            raise SceneMapError("INVALID_STATE", "仅停用项目允许删除")
        project.is_deleted = True
        project.updated_at = datetime.utcnow()
        self.db.commit()
        return {"deleted": True}

    def _require_project_with_data_source(self, project_id: int) -> tuple[ProjectModel, DataSourceModel]:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        data_source = self.repo.get_data_source(project_id)
        if data_source is None:
            raise SceneMapError("CONFIG_MISSING", "项目依赖数据源不存在")
        return project, data_source

    def _upsert_config(
        self,
        project: ProjectModel,
        payload: ProjectCreate | ProjectUpdate,
        source_fields: list[DataSourceField],
    ) -> DataSourceModel:
        source = DataSourceModel(
            project_id=project.id,
            source_type=payload.data_source.source_type,
            source_name=payload.data_source.source_name.strip(),
            source_table=payload.data_source.source_table.strip(),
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
                display_alias=(item.display_alias or item.source_field_name).strip(),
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
                item_alias=(item.item_alias or item.source_field_name).strip(),
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(payload.annotation_items, start=1)
        ]
        result_options = [
            AnnotationResultOptionModel(
                project_id=project.id,
                result_name=item.result_name.strip(),
                result_code=(item.result_code or make_result_code(item.result_name)).strip(),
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
        result_codes = [
            (item.result_code or make_result_code(item.result_name)).strip()
            for item in payload.result_options
        ]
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
            return self.list_source_fields(payload.data_source.source_table)
        except SceneMapError as exc:
            if (
                fallback_data_source is not None
                and fallback_data_source.source_table == payload.data_source.source_table.strip()
            ):
                snapshots = self._snapshot_fields(fallback_data_source)
                if snapshots:
                    logger.bind(
                        data_source_id=fallback_data_source.id,
                        source_table=fallback_data_source.source_table,
                        error_code=exc.code,
                    ).warning("validating project payload with data source field snapshot")
                    return snapshots
            raise

    def _snapshot_fields(self, data_source: DataSourceModel) -> list[DataSourceField]:
        return [
            DataSourceField(
                source_field_name=item.source_field_name,
                field_type=item.field_type,
                default_label=item.default_label,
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
                default_label=(item.default_label or item.source_field_name).strip()[:120],
                source_comment=(item.default_label or "").strip()[:500],
                sort_order=index,
                is_deleted=False,
            )
            for index, item in enumerate(source_fields, start=1)
        ]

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
        return ProjectListItem(
            id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            owner_id=project.owner_id,
            owner_name=project.owner_name,
            start_date=project.start_date,
            end_date=project.end_date,
            description=project.description,
            status=project.status,
            status_label=PROJECT_STATUS_LABELS.get(project.status, project.status),
            data_source_name=data_source.source_name if data_source else None,
            data_source_table=data_source.source_table if data_source else None,
            display_field_count=len(self.repo.list_display_fields(project.id)),
            annotation_item_count=len(self.repo.list_annotation_items(project.id)),
            result_option_count=len(self.repo.list_result_options(project.id)),
            created_by=project.created_by,
            created_at=project.created_at,
            updated_by=project.updated_by,
            updated_at=project.updated_at,
        )

    def _to_detail(self, project: ProjectModel, data_source: DataSourceModel) -> ProjectDetail:
        base = self._to_list_item(project).model_dump()
        return ProjectDetail(
            **base,
            data_source=ProjectDataSource(
                id=data_source.id,
                source_type=data_source.source_type,
                source_name=data_source.source_name,
                source_table=data_source.source_table,
                description=data_source.description,
            ),
            display_fields=[
                ProjectDisplayField(
                    id=item.id,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    display_alias=item.display_alias,
                    sort_order=item.sort_order,
                )
                for item in self.repo.list_display_fields(project.id)
            ],
            annotation_items=[
                AnnotationItem(
                    id=item.id,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    item_alias=item.item_alias,
                    sort_order=item.sort_order,
                )
                for item in self.repo.list_annotation_items(project.id)
            ],
            result_options=[
                AnnotationResultOption(
                    id=item.id,
                    result_name=item.result_name,
                    result_code=item.result_code,
                    sort_order=item.sort_order,
                )
                for item in self.repo.list_result_options(project.id)
            ],
        )
