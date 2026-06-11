from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from app.domains.enums import FileAssetStatus, ProjectStatus, SceneCategoryStatus
from app.domains.scene_categories import normalize_name
from app.models.files import FileAsset
from app.models.projects import (
    Project,
    SceneCategoryImage,
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)


@dataclass(frozen=True)
class SceneCategoryFlatRecord:
    project: Project
    primary: SceneCategoryPrimary
    secondary: SceneCategorySecondary
    tertiary: SceneCategoryTertiary


@dataclass(frozen=True)
class SceneCategoryImageRecord:
    image: SceneCategoryImage
    file_asset: FileAsset


class SceneCategoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_projects(self) -> list[Project]:
        return list(
            self.db.scalars(
                select(Project)
                .where(
                    Project.is_deleted.is_(False),
                    Project.status == ProjectStatus.ENABLED.value,
                )
                .order_by(Project.id.desc())
            ).all()
        )

    def get_project(self, project_id: int) -> Project | None:
        return self.db.scalar(
            select(Project).where(Project.id == project_id, Project.is_deleted.is_(False))
        )

    def find_project_by_reference(self, reference: str) -> Project | None:
        clean = reference.strip()
        if not clean:
            return None
        if clean.isdigit():
            project = self.get_project(int(clean))
            if project is not None:
                return project
        return self.db.scalar(
            select(Project)
            .where(
                Project.is_deleted.is_(False),
                (Project.project_code == clean) | (Project.project_name == clean),
            )
            .order_by(Project.id.desc())
        )

    def list_flat(
        self,
        *,
        project_id: int | None = None,
        level_1_name: str | None = None,
        level_2_name: str | None = None,
        level_3_name: str | None = None,
        created_by: str | None = None,
        area: str | None = None,
        status: str | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[SceneCategoryFlatRecord], int]:
        stmt: Select[
            tuple[Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary]
        ] = (
            select(Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary)
            .join(SceneCategoryPrimary, SceneCategoryPrimary.project_id == Project.id)
            .join(
                SceneCategorySecondary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .join(
                SceneCategoryTertiary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .where(
                Project.is_deleted.is_(False),
                SceneCategoryPrimary.is_deleted.is_(False),
                SceneCategorySecondary.is_deleted.is_(False),
                SceneCategoryTertiary.is_deleted.is_(False),
            )
        )
        if project_id is not None:
            stmt = stmt.where(Project.id == project_id)
        if status:
            stmt = stmt.where(SceneCategoryTertiary.status == status)
        if area:
            stmt = stmt.where(SceneCategoryTertiary.area == area)
        if level_1_name:
            stmt = stmt.where(SceneCategoryPrimary.category_name.like(f"%{level_1_name.strip()}%"))
        if level_2_name:
            stmt = stmt.where(
                SceneCategorySecondary.category_name.like(f"%{level_2_name.strip()}%")
            )
        if level_3_name:
            stmt = stmt.where(SceneCategoryTertiary.category_name.like(f"%{level_3_name.strip()}%"))
        if created_by:
            stmt = stmt.where(SceneCategoryTertiary.created_by.like(f"%{created_by.strip()}%"))
        total = (
            self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        )
        stmt = (
            stmt.order_by(
                SceneCategoryTertiary.updated_at.desc(),
                SceneCategoryTertiary.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        return [SceneCategoryFlatRecord(*row) for row in self.db.execute(stmt).all()], total

    def list_level_1(self, project_id: int) -> list[SceneCategoryPrimary]:
        return list(
            self.db.scalars(
                select(SceneCategoryPrimary)
                .where(
                    SceneCategoryPrimary.project_id == project_id,
                    SceneCategoryPrimary.is_deleted.is_(False),
                )
                .order_by(SceneCategoryPrimary.sort_order.asc(), SceneCategoryPrimary.id.asc())
            ).all()
        )

    def list_level_2(self, level_1_id: int) -> list[SceneCategorySecondary]:
        return list(
            self.db.scalars(
                select(SceneCategorySecondary)
                .where(
                    SceneCategorySecondary.primary_category_id == level_1_id,
                    SceneCategorySecondary.is_deleted.is_(False),
                )
                .order_by(SceneCategorySecondary.sort_order.asc(), SceneCategorySecondary.id.asc())
            ).all()
        )

    def get_level_1(self, level_1_id: int) -> SceneCategoryPrimary | None:
        return self.db.scalar(
            select(SceneCategoryPrimary).where(
                SceneCategoryPrimary.id == level_1_id,
                SceneCategoryPrimary.is_deleted.is_(False),
            )
        )

    def get_level_2(self, level_2_id: int) -> SceneCategorySecondary | None:
        return self.db.scalar(
            select(SceneCategorySecondary).where(
                SceneCategorySecondary.id == level_2_id,
                SceneCategorySecondary.is_deleted.is_(False),
            )
        )

    def get_level_3(self, level_3_id: int) -> SceneCategoryTertiary | None:
        return self.db.scalar(
            select(SceneCategoryTertiary).where(
                SceneCategoryTertiary.id == level_3_id,
                SceneCategoryTertiary.is_deleted.is_(False),
            )
        )

    def find_level_1(self, project_id: int, name: str) -> SceneCategoryPrimary | None:
        normalized = normalize_name(name)
        for item in self.list_level_1(project_id):
            if normalize_name(item.category_name) == normalized:
                return item
        return None

    def find_level_2(self, level_1_id: int, name: str) -> SceneCategorySecondary | None:
        normalized = normalize_name(name)
        for item in self.list_level_2(level_1_id):
            if normalize_name(item.category_name) == normalized:
                return item
        return None

    def find_level_3(self, level_2_id: int, name: str) -> SceneCategoryTertiary | None:
        normalized = normalize_name(name)
        rows = self.db.scalars(
            select(SceneCategoryTertiary).where(
                SceneCategoryTertiary.secondary_category_id == level_2_id,
                SceneCategoryTertiary.is_deleted.is_(False),
            )
        ).all()
        for item in rows:
            if normalize_name(item.category_name) == normalized:
                return item
        return None

    def create_level_1(
        self,
        *,
        project_id: int,
        category_code: str,
        name: str,
        definition: str,
        actor_id: str,
        actor_name: str,
    ) -> SceneCategoryPrimary:
        item = SceneCategoryPrimary(
            project_id=project_id,
            category_code=category_code,
            category_name=name.strip(),
            category_definition=definition.strip(),
            sort_order=self._next_primary_sort_order(project_id),
            is_deleted=False,
            created_by_id=actor_id,
            created_by=actor_name,
            updated_by_id=actor_id,
            updated_by=actor_name,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def create_level_2(
        self,
        *,
        level_1_id: int,
        category_code: str,
        name: str,
        definition: str,
        actor_id: str,
        actor_name: str,
    ) -> SceneCategorySecondary:
        item = SceneCategorySecondary(
            primary_category_id=level_1_id,
            category_code=category_code,
            category_name=name.strip(),
            category_definition=definition.strip(),
            sort_order=self._next_secondary_sort_order(level_1_id),
            is_deleted=False,
            created_by_id=actor_id,
            created_by=actor_name,
            updated_by_id=actor_id,
            updated_by=actor_name,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def create_level_3(
        self,
        *,
        level_2_id: int,
        category_code: str,
        name: str,
        definition: str,
        keywords_text: str,
        area: str,
        remark: str,
        actor_id: str,
        actor_name: str,
        status: str = SceneCategoryStatus.DRAFT.value,
    ) -> SceneCategoryTertiary:
        item = SceneCategoryTertiary(
            secondary_category_id=level_2_id,
            category_code=category_code,
            category_name=name.strip(),
            category_definition=definition.strip(),
            keywords_text=keywords_text,
            area=area,
            status=status,
            remark=remark.strip(),
            sort_order=self._next_tertiary_sort_order(level_2_id),
            is_deleted=False,
            created_by_id=actor_id,
            created_by=actor_name,
            updated_by_id=actor_id,
            updated_by=actor_name,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def update_level_3(
        self,
        level_3: SceneCategoryTertiary,
        *,
        name: str,
        definition: str,
        keywords_text: str,
        area: str,
        remark: str,
        actor_id: str,
        actor_name: str,
    ) -> SceneCategoryTertiary:
        level_3.category_name = name.strip()
        level_3.category_definition = definition.strip()
        level_3.keywords_text = keywords_text
        level_3.area = area
        level_3.remark = remark.strip()
        level_3.updated_by_id = actor_id
        level_3.updated_by = actor_name
        self.db.flush()
        return level_3

    def update_level_3_status(
        self,
        level_3: SceneCategoryTertiary,
        *,
        status: str,
        actor_id: str,
        actor_name: str,
    ) -> SceneCategoryTertiary:
        level_3.status = status
        level_3.updated_by_id = actor_id
        level_3.updated_by = actor_name
        self.db.flush()
        return level_3

    def soft_delete_level_3(
        self,
        level_3: SceneCategoryTertiary,
        *,
        actor_id: str,
        actor_name: str,
    ) -> None:
        level_3.is_deleted = True
        level_3.updated_by_id = actor_id
        level_3.updated_by = actor_name
        self.db.flush()

    def list_images_by_tertiary_ids(
        self, tertiary_ids: list[int]
    ) -> dict[int, list[SceneCategoryImageRecord]]:
        if not tertiary_ids:
            return {}
        rows = self.db.execute(
            select(SceneCategoryImage, FileAsset)
            .join(FileAsset, SceneCategoryImage.file_asset_id == FileAsset.id)
            .where(
                SceneCategoryImage.tertiary_category_id.in_(tertiary_ids),
                FileAsset.is_deleted.is_(False),
                FileAsset.status == FileAssetStatus.ACTIVE.value,
            )
            .order_by(
                SceneCategoryImage.tertiary_category_id.asc(),
                SceneCategoryImage.sort_order.asc(),
                SceneCategoryImage.id.asc(),
            )
        ).all()
        grouped: dict[int, list[SceneCategoryImageRecord]] = {}
        for image, file_asset in rows:
            grouped.setdefault(image.tertiary_category_id, []).append(
                SceneCategoryImageRecord(image=image, file_asset=file_asset)
            )
        return grouped

    def replace_level_3_images(
        self,
        *,
        level_3_id: int,
        file_assets: list[FileAsset],
        actor_id: str,
        actor_name: str,
    ) -> set[int]:
        previous_file_asset_ids = {
            int(file_asset_id)
            for file_asset_id in self.db.scalars(
                select(SceneCategoryImage.file_asset_id).where(
                    SceneCategoryImage.tertiary_category_id == level_3_id
                )
            ).all()
        }
        next_file_asset_ids = {item.id for item in file_assets}
        self.db.execute(
            delete(SceneCategoryImage).where(SceneCategoryImage.tertiary_category_id == level_3_id)
        )
        for index, file_asset in enumerate(file_assets, start=1):
            self.db.add(
                SceneCategoryImage(
                    tertiary_category_id=level_3_id,
                    file_asset_id=file_asset.id,
                    sort_order=index,
                    created_by_id=actor_id,
                    created_by=actor_name,
                )
            )
        self.db.flush()
        return previous_file_asset_ids - next_file_asset_ids

    def has_active_purpose_for_project(self, project_id: int) -> bool:
        count = self.db.scalar(
            select(func.count())
            .select_from(SceneCategoryTertiary)
            .join(
                SceneCategorySecondary,
                SceneCategoryTertiary.secondary_category_id == SceneCategorySecondary.id,
            )
            .join(
                SceneCategoryPrimary,
                SceneCategorySecondary.primary_category_id == SceneCategoryPrimary.id,
            )
            .where(
                SceneCategoryPrimary.project_id == project_id,
                SceneCategoryPrimary.is_deleted.is_(False),
                SceneCategorySecondary.is_deleted.is_(False),
                SceneCategoryTertiary.is_deleted.is_(False),
            )
        )
        return bool(count)

    def _next_primary_sort_order(self, project_id: int) -> int:
        return (
            int(
                self.db.scalar(
                    select(func.count())
                    .select_from(SceneCategoryPrimary)
                    .where(
                        SceneCategoryPrimary.project_id == project_id,
                        SceneCategoryPrimary.is_deleted.is_(False),
                    )
                )
                or 0
            )
            + 1
        )

    def _next_secondary_sort_order(self, level_1_id: int) -> int:
        return (
            int(
                self.db.scalar(
                    select(func.count())
                    .select_from(SceneCategorySecondary)
                    .where(
                        SceneCategorySecondary.primary_category_id == level_1_id,
                        SceneCategorySecondary.is_deleted.is_(False),
                    )
                )
                or 0
            )
            + 1
        )

    def _next_tertiary_sort_order(self, level_2_id: int) -> int:
        return (
            int(
                self.db.scalar(
                    select(func.count())
                    .select_from(SceneCategoryTertiary)
                    .where(
                        SceneCategoryTertiary.secondary_category_id == level_2_id,
                        SceneCategoryTertiary.is_deleted.is_(False),
                    )
                )
                or 0
            )
            + 1
        )
