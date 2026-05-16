from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.projects import (
    AnnotationItem,
    AnnotationResultOption,
    DataSource,
    DataSourceFieldSnapshot,
    Project,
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
        stmt = stmt.order_by(Project.updated_at.desc(), Project.id.desc()).offset(offset).limit(limit)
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
            select(Project).where(Project.project_name == project_name, Project.is_deleted.is_(False))
        )

    def add_project(self, project: Project) -> Project:
        self.db.add(project)
        self.db.flush()
        return project

    def get_data_source(self, project_id: int) -> DataSource | None:
        return self.db.scalar(
            select(DataSource).where(DataSource.project_id == project_id, DataSource.is_deleted.is_(False))
        )

    def replace_data_source(self, project_id: int, data_source: DataSource) -> DataSource:
        existing = self.get_data_source(project_id)
        if existing:
            existing.source_type = data_source.source_type
            existing.source_name = data_source.source_name
            existing.source_table = data_source.source_table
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
                .where(AnnotationItem.project_id == project_id, AnnotationItem.is_deleted.is_(False))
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

    def list_field_snapshots(self, data_source_id: int) -> list[DataSourceFieldSnapshot]:
        return list(
            self.db.scalars(
                select(DataSourceFieldSnapshot)
                .where(
                    DataSourceFieldSnapshot.data_source_id == data_source_id,
                    DataSourceFieldSnapshot.is_deleted.is_(False),
                )
                .order_by(DataSourceFieldSnapshot.sort_order.asc(), DataSourceFieldSnapshot.id.asc())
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
        for item in self.list_display_fields(project_id):
            self.db.delete(item)
        for item in self.list_annotation_items(project_id):
            self.db.delete(item)
        for item in self.list_result_options(project_id):
            self.db.delete(item)
        self.db.flush()
        for item in display_fields:
            item.project_id = project_id
            item.data_source_id = data_source_id
            self.db.add(item)
        for item in annotation_items:
            item.project_id = project_id
            item.data_source_id = data_source_id
            self.db.add(item)
        for item in result_options:
            item.project_id = project_id
            self.db.add(item)
        self.db.flush()
