from __future__ import annotations

from dataclasses import asdict
from uuid import uuid4

from app.core.exceptions import SceneMapError
from app.domains.scene_categories import AREA_VALUES, normalize_name
from app.repositories.scene_categories import (
    Level1Record,
    Level2Record,
    LocalSceneCategoryRepository,
    scene_category_repository,
)
from app.schemas.scene_categories import (
    CategoryCandidate,
    ImportErrorItem,
    ImportWarningItem,
    ParentCategoryInput,
    ProjectOption,
    SceneCategoryCreate,
    SceneCategoryImportRow,
    SceneCategoryItem,
    SceneCategoryList,
    SceneCategoryUpdate,
)


class SceneCategoryService:
    def __init__(self, repo: LocalSceneCategoryRepository) -> None:
        self.repo = repo
        self._import_batches: dict[str, list[SceneCategoryImportRow]] = {}

    def reset_local_data(self) -> None:
        self.repo.reset()
        self._import_batches.clear()

    def list_projects(self) -> list[ProjectOption]:
        return [ProjectOption(**asdict(item)) for item in self.repo.list_projects()]

    def list_scene_categories(
        self,
        *,
        project_id: int | None,
        level_1_name: str | None,
        level_2_name: str | None,
        level_3_name: str | None,
        area: str | None,
    ) -> SceneCategoryList:
        if area is not None and area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "作用区域不在可选范围内")
        rows = self.repo.list_flat(
            project_id=project_id,
            level_1_name=level_1_name,
            level_2_name=level_2_name,
            level_3_name=level_3_name,
            area=area,
        )
        items = [
            SceneCategoryItem(
                project_id=row.project.id,
                project_name=row.project.name,
                project_owner_name=row.project.owner_name,
                level_1_id=row.level_1.id,
                level_1_name=row.level_1.name,
                level_1_definition=row.level_1.definition,
                level_2_id=row.level_2.id,
                level_2_name=row.level_2.name,
                level_2_definition=row.level_2.definition,
                level_3_id=row.level_3.id,
                level_3_name=row.level_3.name,
                level_3_definition=row.level_3.definition,
                keywords=row.level_3.keywords,
                area=row.level_3.area,
                remark=row.level_3.remark,
            )
            for row in rows
        ]
        return SceneCategoryList(items=items, total=len(items))

    def list_level_1(self, project_id: int) -> list[CategoryCandidate]:
        self._require_project(project_id)
        return [
            CategoryCandidate(id=item.id, name=item.name, definition=item.definition)
            for item in self.repo.list_level_1(project_id)
        ]

    def list_level_2(self, level_1_id: int) -> list[CategoryCandidate]:
        self._require_level_1(level_1_id)
        return [
            CategoryCandidate(id=item.id, name=item.name, definition=item.definition)
            for item in self.repo.list_level_2(level_1_id)
        ]

    def create_scene_category(self, payload: SceneCategoryCreate) -> SceneCategoryItem:
        self._require_project(payload.project_id)
        self._require_area(payload.area)
        level_1 = self._resolve_level_1(payload.project_id, payload.level_1, reuse=False)
        level_2 = self._resolve_level_2(level_1.id, payload.level_2, reuse=False)
        self._ensure_level_3_available(level_2.id, payload.level_3_name)
        self.repo.create_level_3(
            level_2.id,
            payload.level_3_name,
            payload.level_3_definition,
            payload.keywords,
            payload.area,
            payload.remark,
        )
        return self._get_item_by_path(level_2.id, payload.level_3_name)

    def update_level_3(self, level_3_id: int, payload: SceneCategoryUpdate) -> SceneCategoryItem:
        self._require_area(payload.area)
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        duplicate = self.repo.find_level_3(level_3.level_2_id, payload.level_3_name)
        if duplicate is not None and duplicate.id != level_3_id:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")
        self.repo.update_level_3(
            level_3_id,
            name=payload.level_3_name,
            definition=payload.level_3_definition,
            keywords=payload.keywords,
            area=payload.area,
            remark=payload.remark,
        )
        return self._get_item_by_path(level_3.level_2_id, payload.level_3_name)

    def delete_level_3(self, level_3_id: int) -> dict[str, bool]:
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        self.repo.soft_delete_level_3(level_3_id)
        return {"deleted": True}

    def validate_import(self, rows: list[SceneCategoryImportRow]) -> dict:
        errors, warnings = self._validate_import_rows(rows)
        if errors:
            return {
                "valid": False,
                "errors": [item.model_dump() for item in errors],
                "warnings": [item.model_dump() for item in warnings],
                "summary": {"total": len(rows), "valid": 0},
            }
        import_batch_id = str(uuid4())
        self._import_batches[import_batch_id] = rows
        return {
            "valid": True,
            "import_batch_id": import_batch_id,
            "errors": [],
            "warnings": [item.model_dump() for item in warnings],
            "summary": {"total": len(rows), "valid": len(rows)},
        }

    def commit_import(self, import_batch_id: str) -> dict:
        rows = self._import_batches.get(import_batch_id)
        if rows is None:
            raise SceneMapError("NOT_FOUND", "导入批次不存在或已过期", status_code=404)
        errors, _warnings = self._validate_import_rows(rows)
        if errors:
            raise SceneMapError(
                "IMPORT_VALIDATION_ERROR",
                "导入校验失败",
                data={"errors": [item.model_dump() for item in errors]},
            )
        for row in rows:
            level_1 = self._get_or_create_level_1(row)
            level_2 = self._get_or_create_level_2(level_1.id, row)
            self.repo.create_level_3(
                level_2.id,
                row.level_3_name,
                row.level_3_definition,
                row.keywords,
                row.area,
                row.remark,
            )
        del self._import_batches[import_batch_id]
        return {"created": len(rows), "import_batch_id": import_batch_id}

    def _validate_import_rows(
        self, rows: list[SceneCategoryImportRow]
    ) -> tuple[list[ImportErrorItem], list[ImportWarningItem]]:
        errors: list[ImportErrorItem] = []
        warnings: list[ImportWarningItem] = []
        seen_paths: set[tuple[int, str, str, str]] = set()
        for index, row in enumerate(rows, start=1):
            if self.repo.get_project(row.project_id) is None:
                errors.append(ImportErrorItem(row_number=index, field="project_id", message="项目不存在"))
            for field in ("level_1_name", "level_2_name", "level_3_name"):
                value = getattr(row, field)
                if not value.strip():
                    errors.append(
                        ImportErrorItem(row_number=index, field=field, message="字段不能为空")
                    )
            if row.area not in AREA_VALUES:
                errors.append(ImportErrorItem(row_number=index, field="area", message="作用区域非法"))
            path = (
                row.project_id,
                normalize_name(row.level_1_name),
                normalize_name(row.level_2_name),
                normalize_name(row.level_3_name),
            )
            if path in seen_paths:
                errors.append(
                    ImportErrorItem(row_number=index, field="level_3_name", message="导入文件内路径重复")
                )
            seen_paths.add(path)
            level_1 = self.repo.find_level_1(row.project_id, row.level_1_name)
            if level_1 and row.level_1_definition.strip() and (
                row.level_1_definition.strip() != level_1.definition
            ):
                warnings.append(
                    ImportWarningItem(
                        row_number=index,
                        field="level_1_definition",
                        message="一级分类已存在，导入不会覆盖已有定义",
                    )
                )
            level_2 = self.repo.find_level_2(level_1.id, row.level_2_name) if level_1 else None
            if level_2 and row.level_2_definition.strip() and (
                row.level_2_definition.strip() != level_2.definition
            ):
                warnings.append(
                    ImportWarningItem(
                        row_number=index,
                        field="level_2_definition",
                        message="二级分类已存在，导入不会覆盖已有定义",
                    )
                )
            if level_2 and self.repo.find_level_3(level_2.id, row.level_3_name):
                errors.append(
                    ImportErrorItem(
                        row_number=index,
                        field="level_3_name",
                        message="同一二级分类下三级分类已存在",
                    )
                )
        return errors, warnings

    def _require_project(self, project_id: int) -> None:
        if self.repo.get_project(project_id) is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)

    def _require_area(self, area: str) -> None:
        if area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "作用区域不在可选范围内")

    def _require_level_1(self, level_1_id: int) -> Level1Record:
        level_1 = self.repo.get_level_1(level_1_id)
        if level_1 is None:
            raise SceneMapError("NOT_FOUND", "一级分类不存在", status_code=404)
        return level_1

    def _require_level_2(self, level_2_id: int) -> Level2Record:
        level_2 = self.repo.get_level_2(level_2_id)
        if level_2 is None:
            raise SceneMapError("NOT_FOUND", "二级分类不存在", status_code=404)
        return level_2

    def _resolve_level_1(
        self, project_id: int, payload: ParentCategoryInput, *, reuse: bool
    ) -> Level1Record:
        if payload.mode == "existing":
            if payload.id is None:
                raise SceneMapError("INVALID_PARAM", "请选择一级分类")
            level_1 = self._require_level_1(payload.id)
            if level_1.project_id != project_id:
                raise SceneMapError("INVALID_PARAM", "一级分类不属于所选项目")
            return level_1
        if not payload.name or not payload.name.strip():
            raise SceneMapError("INVALID_PARAM", "一级分类名称不能为空")
        existing = self.repo.find_level_1(project_id, payload.name)
        if existing is not None:
            if reuse:
                return existing
            raise SceneMapError("DUPLICATE", "同一项目下一级分类名称不能重复")
        return self.repo.create_level_1(project_id, payload.name, payload.definition)

    def _resolve_level_2(
        self, level_1_id: int, payload: ParentCategoryInput, *, reuse: bool
    ) -> Level2Record:
        if payload.mode == "existing":
            if payload.id is None:
                raise SceneMapError("INVALID_PARAM", "请选择二级分类")
            level_2 = self._require_level_2(payload.id)
            if level_2.level_1_id != level_1_id:
                raise SceneMapError("INVALID_PARAM", "二级分类不属于所选一级分类")
            return level_2
        if not payload.name or not payload.name.strip():
            raise SceneMapError("INVALID_PARAM", "二级分类名称不能为空")
        existing = self.repo.find_level_2(level_1_id, payload.name)
        if existing is not None:
            if reuse:
                return existing
            raise SceneMapError("DUPLICATE", "同一一级分类下二级分类名称不能重复")
        return self.repo.create_level_2(level_1_id, payload.name, payload.definition)

    def _ensure_level_3_available(self, level_2_id: int, level_3_name: str) -> None:
        if self.repo.find_level_3(level_2_id, level_3_name) is not None:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")

    def _get_or_create_level_1(self, row: SceneCategoryImportRow) -> Level1Record:
        existing = self.repo.find_level_1(row.project_id, row.level_1_name)
        if existing is not None:
            return existing
        return self.repo.create_level_1(row.project_id, row.level_1_name, row.level_1_definition)

    def _get_or_create_level_2(self, level_1_id: int, row: SceneCategoryImportRow) -> Level2Record:
        existing = self.repo.find_level_2(level_1_id, row.level_2_name)
        if existing is not None:
            return existing
        return self.repo.create_level_2(level_1_id, row.level_2_name, row.level_2_definition)

    def _get_item_by_path(self, level_2_id: int, level_3_name: str) -> SceneCategoryItem:
        level_3 = self.repo.find_level_3(level_2_id, level_3_name)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        level_2 = self._require_level_2(level_3.level_2_id)
        level_1 = self._require_level_1(level_2.level_1_id)
        project = self.repo.get_project(level_1.project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        return SceneCategoryItem(
            project_id=project.id,
            project_name=project.name,
            project_owner_name=project.owner_name,
            level_1_id=level_1.id,
            level_1_name=level_1.name,
            level_1_definition=level_1.definition,
            level_2_id=level_2.id,
            level_2_name=level_2.name,
            level_2_definition=level_2.definition,
            level_3_id=level_3.id,
            level_3_name=level_3.name,
            level_3_definition=level_3.definition,
            keywords=level_3.keywords,
            area=level_3.area,
            remark=level_3.remark,
        )


scene_category_service = SceneCategoryService(scene_category_repository)
