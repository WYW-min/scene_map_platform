from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
    ProjectCoverageCondition,
    ProjectDataDisplayConfig,
    ProjectDisplayField,
)


class ProjectRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_projects(
        self,
        *,
        project_name: str | None = None,
        owner_name: str | None = None,
        created_by: str | None = None,
        status: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Project], int]:
        stmt: Select[tuple[Project]] = select(Project).where(Project.is_deleted.is_(False))
        count_stmt = select(func.count()).select_from(Project).where(Project.is_deleted.is_(False))
        if project_name:
            condition = Project.project_name.like(f"%{project_name}%")
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
        if owner_name:
            condition = Project.owner_name.like(f"%{owner_name}%")
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
        if created_by:
            condition = Project.created_by.like(f"%{created_by}%")
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
        if status:
            condition = Project.status == status
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
        stmt = (
            stmt.order_by(Project.updated_at.desc(), Project.id.desc()).offset(offset).limit(limit)
        )
        return list(self.db.scalars(stmt).all()), int(self.db.scalar(count_stmt) or 0)

    def list_enabled_projects(self) -> list[Project]:
        return list(
            self.db.scalars(
                select(Project)
                .where(Project.is_deleted.is_(False), Project.status == "enabled")
                .order_by(Project.id.desc())
            ).all()
        )

    def get_project(self, project_id: int) -> Project | None:
        return self.db.scalar(
            select(Project).where(Project.id == project_id, Project.is_deleted.is_(False))
        )

    def get_project_by_name(self, project_name: str) -> Project | None:
        return self.db.scalar(
            select(Project).where(
                Project.project_name == project_name, Project.is_deleted.is_(False)
            )
        )

    def get_project_by_code(self, project_code: str) -> Project | None:
        return self.db.scalar(select(Project).where(Project.project_code == project_code))

    def max_project_code_sequence(self, scope_date: str) -> int:
        prefix = f"PRJ-{scope_date}-"
        codes = self.db.scalars(
            select(Project.project_code).where(Project.project_code.like(f"{prefix}%"))
        ).all()
        max_sequence = 0
        for code in codes:
            suffix = str(code).removeprefix(prefix)
            if suffix.isdigit():
                max_sequence = max(max_sequence, int(suffix))
        return max_sequence

    def add_project(self, project: Project) -> Project:
        self.db.add(project)
        self.db.flush()
        return project

    def get_data_source(self, project_id: int) -> DataSource | None:
        return self.db.scalar(
            select(DataSource).where(
                DataSource.project_id == project_id, DataSource.is_deleted.is_(False)
            )
        )

    def replace_data_source(self, project_id: int, data_source: DataSource) -> DataSource:
        existing = self.get_data_source(project_id)
        if existing:
            existing.connection_code = data_source.connection_code
            existing.source_name = data_source.source_name
            existing.source_identifier = data_source.source_identifier
            existing.description = data_source.description
            self.db.flush()
            return existing
        self.db.add(data_source)
        self.db.flush()
        return data_source

    def list_display_fields(self, project_id: int) -> list[ProjectDisplayField]:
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

    def list_annotation_items(self, project_id: int) -> list[AnnotationItem]:
        return list(
            self.db.scalars(
                select(AnnotationItem)
                .where(
                    AnnotationItem.project_id == project_id, AnnotationItem.is_deleted.is_(False)
                )
                .order_by(AnnotationItem.sort_order.asc(), AnnotationItem.id.asc())
            ).all()
        )

    def list_result_options(self, project_id: int) -> list[AnnotationResultOption]:
        return list(
            self.db.scalars(
                select(AnnotationResultOption)
                .where(
                    AnnotationResultOption.project_id == project_id,
                    AnnotationResultOption.is_deleted.is_(False),
                )
                .order_by(AnnotationResultOption.sort_order.asc(), AnnotationResultOption.id.asc())
            ).all()
        )

    def get_data_display_config(self, project_id: int) -> ProjectDataDisplayConfig | None:
        return self.db.scalar(
            select(ProjectDataDisplayConfig).where(
                ProjectDataDisplayConfig.project_id == project_id
            )
        )

    def list_coverage_conditions(self, project_id: int) -> list[ProjectCoverageCondition]:
        return list(
            self.db.scalars(
                select(ProjectCoverageCondition)
                .where(ProjectCoverageCondition.project_id == project_id)
                .order_by(
                    ProjectCoverageCondition.sort_order.asc(),
                    ProjectCoverageCondition.id.asc(),
                )
            ).all()
        )

    def replace_data_display_config(
        self,
        *,
        project_id: int,
        config: ProjectDataDisplayConfig,
        coverage_conditions: list[ProjectCoverageCondition],
    ) -> None:
        existing = self.get_data_display_config(project_id)
        if existing:
            existing.display_modules = config.display_modules
            existing.positive_result_codes = config.positive_result_codes
        else:
            config.project_id = project_id
            self.db.add(config)

        self.db.flush()
        existing_conditions = self.db.scalars(
            select(ProjectCoverageCondition).where(
                ProjectCoverageCondition.project_id == project_id
            )
        ).all()
        for item in existing_conditions:
            self.db.delete(item)
        self.db.flush()
        for item in coverage_conditions:
            item.project_id = project_id
            self.db.add(item)
        self.db.flush()

    def list_field_snapshots(self, data_source_id: int) -> list[DataSourceFieldSnapshot]:
        return list(
            self.db.scalars(
                select(DataSourceFieldSnapshot)
                .where(
                    DataSourceFieldSnapshot.data_source_id == data_source_id,
                    DataSourceFieldSnapshot.is_deleted.is_(False),
                )
                .order_by(
                    DataSourceFieldSnapshot.sort_order.asc(), DataSourceFieldSnapshot.id.asc()
                )
            ).all()
        )

    def replace_field_snapshots(
        self,
        *,
        data_source_id: int,
        snapshots: list[DataSourceFieldSnapshot],
    ) -> None:
        existing = self.db.scalars(
            select(DataSourceFieldSnapshot).where(
                DataSourceFieldSnapshot.data_source_id == data_source_id
            )
        ).all()
        for item in existing:
            self.db.delete(item)
        self.db.flush()
        for item in snapshots:
            item.data_source_id = data_source_id
            self.db.add(item)
        self.db.flush()

    def replace_children(
        self,
        *,
        project_id: int,
        data_source_id: int,
        display_fields: list[ProjectDisplayField],
        annotation_items: list[AnnotationItem],
        result_options: list[AnnotationResultOption],
    ) -> None:
        self._sync_display_fields(
            project_id=project_id,
            data_source_id=data_source_id,
            display_fields=display_fields,
        )
        self._sync_annotation_items(
            project_id=project_id,
            data_source_id=data_source_id,
            annotation_items=annotation_items,
        )
        self._sync_result_options(
            project_id=project_id,
            result_options=result_options,
        )
        self.db.flush()

    def _sync_display_fields(
        self,
        *,
        project_id: int,
        data_source_id: int,
        display_fields: list[ProjectDisplayField],
    ) -> None:
        existing = list(
            self.db.scalars(
                select(ProjectDisplayField).where(ProjectDisplayField.project_id == project_id)
            ).all()
        )
        existing_by_name = {item.source_field_name: item for item in existing}
        incoming_names: set[str] = set()

        for item in display_fields:
            incoming_names.add(item.source_field_name)
            existing_item = existing_by_name.get(item.source_field_name)
            if existing_item is None:
                item.project_id = project_id
                item.data_source_id = data_source_id
                self.db.add(item)
                continue
            existing_item.data_source_id = data_source_id
            existing_item.field_type = item.field_type
            existing_item.display_alias = item.display_alias
            existing_item.sort_order = item.sort_order
            existing_item.is_deleted = False

        for item in existing:
            if item.source_field_name not in incoming_names:
                item.is_deleted = True

    def _sync_annotation_items(
        self,
        *,
        project_id: int,
        data_source_id: int,
        annotation_items: list[AnnotationItem],
    ) -> None:
        existing = list(
            self.db.scalars(
                select(AnnotationItem).where(AnnotationItem.project_id == project_id)
            ).all()
        )
        existing_by_name = {item.source_field_name: item for item in existing}
        incoming_names: set[str] = set()

        for item in annotation_items:
            incoming_names.add(item.source_field_name)
            existing_item = existing_by_name.get(item.source_field_name)
            if existing_item is None:
                item.project_id = project_id
                item.data_source_id = data_source_id
                self.db.add(item)
                continue
            existing_item.data_source_id = data_source_id
            existing_item.field_type = item.field_type
            existing_item.item_alias = item.item_alias
            existing_item.sort_order = item.sort_order
            existing_item.is_deleted = False

        for item in existing:
            if item.source_field_name not in incoming_names:
                item.is_deleted = True

    def _sync_result_options(
        self,
        *,
        project_id: int,
        result_options: list[AnnotationResultOption],
    ) -> None:
        existing = list(
            self.db.scalars(
                select(AnnotationResultOption).where(
                    AnnotationResultOption.project_id == project_id
                )
            ).all()
        )
        existing_by_code = {item.result_code: item for item in existing}
        existing_by_name = {item.result_name: item for item in existing}
        incoming_ids: set[int] = set()

        for item in result_options:
            existing_item = existing_by_code.get(item.result_code) or existing_by_name.get(
                item.result_name
            )
            if existing_item is None:
                item.project_id = project_id
                self.db.add(item)
                continue
            incoming_ids.add(existing_item.id)
            existing_item.result_name = item.result_name
            existing_item.sort_order = item.sort_order
            existing_item.is_deleted = False

        for item in existing:
            if item.id not in incoming_ids:
                item.is_deleted = True
