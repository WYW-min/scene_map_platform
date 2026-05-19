from __future__ import annotations

from io import BytesIO
from uuid import uuid4

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import ProjectStatus
from app.domains.scene_categories import AREA_VALUES, join_keywords, split_keywords
from app.models.projects import Project, SceneCategoryPrimary, SceneCategorySecondary, SceneCategoryTertiary
from app.repositories.scene_categories import SceneCategoryRepository
from app.repositories.standard_rules import StandardRuleRepository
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
from app.services.audit_logs import AuditLogService, AuditRequestContext
from app.services.projects import ProjectActor


_IMPORT_BATCHES: dict[str, list[SceneCategoryImportRow]] = {}

_IMPORT_TEMPLATE_HEADERS = [
    "所属项目",
    "一级分类名称",
    "一级分类定义",
    "二级分类名称",
    "二级分类定义",
    "三级分类名称",
    "三级分类定义",
    "关键词",
    "作用区域",
    "备注",
]
_IMPORT_FIELD_BY_HEADER = {
    "一级分类名称": "level_1_name",
    "一级分类定义": "level_1_definition",
    "二级分类名称": "level_2_name",
    "二级分类定义": "level_2_definition",
    "三级分类名称": "level_3_name",
    "三级分类定义": "level_3_definition",
    "关键词": "keywords",
    "作用区域": "area",
    "备注": "remark",
}
_IMPORT_HEADER_BY_FIELD = {
    "project_id": "所属项目",
    **{field: header for header, field in _IMPORT_FIELD_BY_HEADER.items()},
}
_IMPORT_REQUIRED_HEADERS = ["所属项目", "一级分类名称", "二级分类名称", "三级分类名称", "作用区域"]
_IMPORT_TEMPLATE_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def clear_scene_category_import_batches() -> None:
    _IMPORT_BATCHES.clear()


class SceneCategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SceneCategoryRepository(db)

    def list_projects(self) -> list[ProjectOption]:
        return [
            ProjectOption(
                id=item.id,
                name=item.project_name,
                project_code=item.project_code,
                owner_name=item.owner_name,
                status=item.status,
            )
            for item in self.repo.list_projects()
        ]

    def list_scene_categories(
        self,
        *,
        project_id: int | None,
        level_1_name: str | None,
        level_2_name: str | None,
        level_3_name: str | None,
        created_by: str | None,
        area: str | None,
    ) -> SceneCategoryList:
        if area is not None and area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "作用区域不在可选范围内")
        rows = self.repo.list_flat(
            project_id=project_id,
            level_1_name=level_1_name,
            level_2_name=level_2_name,
            level_3_name=level_3_name,
            created_by=created_by,
            area=area,
        )
        items = [self._to_item(row.project, row.primary, row.secondary, row.tertiary) for row in rows]
        return SceneCategoryList(items=items, total=len(items))

    def list_level_1(self, project_id: int) -> list[CategoryCandidate]:
        self._require_project(project_id)
        return [
            CategoryCandidate(id=item.id, name=item.category_name, definition=item.category_definition)
            for item in self.repo.list_level_1(project_id)
        ]

    def list_level_2(self, level_1_id: int) -> list[CategoryCandidate]:
        self._require_level_1(level_1_id)
        return [
            CategoryCandidate(id=item.id, name=item.category_name, definition=item.category_definition)
            for item in self.repo.list_level_2(level_1_id)
        ]

    def create_scene_category(
        self,
        payload: SceneCategoryCreate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> SceneCategoryItem:
        self._require_enabled_project(payload.project_id)
        self._require_area(payload.area)
        try:
            level_1 = self._resolve_level_1(payload.project_id, payload.level_1, reuse=False, actor=actor)
            level_2 = self._resolve_level_2(level_1.id, payload.level_2, reuse=False, actor=actor)
            self._ensure_level_3_available(level_2.id, payload.level_3_name)
            purpose = self.repo.create_level_3(
                level_2_id=level_2.id,
                name=payload.level_3_name,
                definition=payload.level_3_definition,
                keywords_text=join_keywords(payload.keywords),
                area=payload.area,
                remark=payload.remark,
                actor_id=actor.user_id,
                actor_name=actor.display_name,
            )
            item = self._to_item_from_level_3(purpose)
            self._record_scene_audit(
                item,
                operation_code="scene.create",
                operation_name="新增场景分类",
                operation_type="create",
                actor=actor,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "场景分类名称重复") from exc
        return item

    def update_level_3(
        self,
        level_3_id: int,
        payload: SceneCategoryUpdate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> SceneCategoryItem:
        self._require_area(payload.area)
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        duplicate = self.repo.find_level_3(level_3.secondary_category_id, payload.level_3_name)
        if duplicate is not None and duplicate.id != level_3_id:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")
        try:
            self.repo.update_level_3(
                level_3,
                name=payload.level_3_name,
                definition=payload.level_3_definition,
                keywords_text=join_keywords(payload.keywords),
                area=payload.area,
                remark=payload.remark,
                actor_id=actor.user_id,
                actor_name=actor.display_name,
            )
            item = self._to_item_from_level_3(level_3)
            self._record_scene_audit(
                item,
                operation_code="scene.update",
                operation_name="编辑场景分类",
                operation_type="update",
                actor=actor,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复") from exc
        return item

    def delete_level_3(
        self,
        level_3_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, bool]:
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        if StandardRuleRepository(self.db).has_rule_for_tertiary_category(level_3_id):
            raise SceneMapError("INVALID_STATE", "三级分类已被标准规则引用，不允许删除")
        item = self._to_item_from_level_3(level_3)
        self.repo.soft_delete_level_3(level_3, actor_id=actor.user_id, actor_name=actor.display_name)
        self._record_scene_audit(
            item,
            operation_code="scene.delete",
            operation_name="删除场景分类",
            operation_type="delete",
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
        return {"deleted": True}

    def validate_import(self, rows: list[SceneCategoryImportRow]) -> dict:
        errors, warnings = self._validate_import_rows(rows)
        if errors:
            invalid_row_numbers = {item.row_number for item in errors}
            return {
                "valid": False,
                "errors": [item.model_dump() for item in errors],
                "warnings": [item.model_dump() for item in warnings],
                "summary": {"total": len(rows), "valid": len(rows) - len(invalid_row_numbers)},
            }
        import_batch_id = str(uuid4())
        _IMPORT_BATCHES[import_batch_id] = rows
        return {
            "valid": True,
            "import_batch_id": import_batch_id,
            "errors": [],
            "warnings": [item.model_dump() for item in warnings],
            "summary": {"total": len(rows), "valid": len(rows)},
        }

    @staticmethod
    def build_import_template() -> bytes:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "场景分类导入"
        sheet.append(_IMPORT_TEMPLATE_HEADERS)
        sheet.append(
            [
                "项目编码/项目名称/项目ID",
                "交易服务",
                "交易链路相关场景",
                "订单咨询",
                "订单履约咨询",
                "发票开具",
                "识别用户咨询发票抬头和开票状态的表达",
                "发票;开票",
                "中国大陆",
                "示例行，导入前请删除或替换",
            ]
        )
        widths = [24, 18, 28, 18, 28, 18, 36, 22, 14, 30]
        header_fill = PatternFill("solid", fgColor="FCE4D6")
        for index, width in enumerate(widths, start=1):
            cell = sheet.cell(row=1, column=index)
            cell.font = Font(bold=True, color="1F2937")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            sheet.column_dimensions[cell.column_letter].width = width
        for row in sheet.iter_rows(min_row=2, max_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.freeze_panes = "A2"

        note = workbook.create_sheet("填写说明")
        note.append(["字段", "说明"])
        notes = [
            ("所属项目", "必填；支持填写项目ID、项目编码或项目名称。"),
            ("一级/二级分类", "已存在时复用，不覆盖已有定义；不存在时新增并写入定义。"),
            ("三级分类名称", "必填；同一二级分类下已存在时校验失败，不覆盖。"),
            ("关键词", "多个关键词使用分号或逗号分隔。"),
            ("作用区域", "必填；可选：中国大陆、中国非大陆、海外。"),
        ]
        for row in notes:
            note.append(list(row))
        note.column_dimensions["A"].width = 20
        note.column_dimensions["B"].width = 72
        for cell in note[1]:
            cell.font = Font(bold=True)

        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def validate_import_file(self, *, content: bytes, filename: str) -> dict:
        rows, parse_errors = self._parse_import_file(content=content, filename=filename)
        if parse_errors:
            return {
                "valid": False,
                "errors": [item.model_dump() for item in parse_errors],
                "warnings": [],
                "summary": {"total": len(rows), "valid": 0},
            }
        return self.validate_import(rows)

    def commit_import(
        self,
        import_batch_id: str,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict:
        rows = _IMPORT_BATCHES.get(import_batch_id)
        if rows is None:
            raise SceneMapError("NOT_FOUND", "导入批次不存在或已过期", status_code=404)
        errors, _warnings = self._validate_import_rows(rows)
        if errors:
            raise SceneMapError(
                "IMPORT_VALIDATION_ERROR",
                "导入校验失败",
                data={"errors": [item.model_dump() for item in errors]},
            )
        try:
            created = 0
            for row in rows:
                level_1 = self._get_or_create_level_1(row, actor=actor)
                level_2 = self._get_or_create_level_2(level_1.id, row, actor=actor)
                self.repo.create_level_3(
                    level_2_id=level_2.id,
                    name=row.level_3_name,
                    definition=row.level_3_definition,
                    keywords_text=join_keywords(row.keywords),
                    area=row.area,
                    remark=row.remark,
                    actor_id=actor.user_id,
                    actor_name=actor.display_name,
                )
                created += 1
            AuditLogService(self.db).record_operation(
                module_code="information.scene",
                module_name="信息配置-场景信息",
                operation_code="scene.import",
                operation_name="批量导入场景分类",
                operation_type="import",
                target_type="scene_category_import",
                target_id=import_batch_id,
                target_code=import_batch_id,
                target_name=f"场景分类导入 {created} 条",
                actor_id=actor.user_id,
                actor_name=actor.display_name,
                actor_role_codes=actor.role_codes,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "导入数据包含重复场景分类") from exc
        del _IMPORT_BATCHES[import_batch_id]
        return {"created": created, "import_batch_id": import_batch_id}

    def _validate_import_rows(
        self, rows: list[SceneCategoryImportRow]
    ) -> tuple[list[ImportErrorItem], list[ImportWarningItem]]:
        errors: list[ImportErrorItem] = []
        warnings: list[ImportWarningItem] = []
        seen_paths: set[tuple[int, str, str, str]] = set()
        for index, row in enumerate(rows, start=1):
            row_number = row.source_row_number or index
            project = self.repo.get_project(row.project_id)
            if project is None:
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "project_id"),
                        message="项目不存在",
                    )
                )
            elif project.status != ProjectStatus.ENABLED.value:
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "project_id"),
                        message="项目已停用",
                    )
                )
            for field in ("level_1_name", "level_2_name", "level_3_name"):
                value = getattr(row, field)
                if not value.strip():
                    errors.append(
                        ImportErrorItem(
                            row_number=row_number,
                            field=self._import_field_label(row, field),
                            message="字段不能为空",
                        )
                    )
            if row.area not in AREA_VALUES:
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "area"),
                        message="作用区域非法",
                    )
                )
            path = (
                row.project_id,
                row.level_1_name.strip().casefold(),
                row.level_2_name.strip().casefold(),
                row.level_3_name.strip().casefold(),
            )
            if path in seen_paths:
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_3_name"),
                        message="导入文件内路径重复",
                    )
                )
            seen_paths.add(path)
            level_1 = self.repo.find_level_1(row.project_id, row.level_1_name) if project else None
            if level_1 and row.level_1_definition.strip() and row.level_1_definition.strip() != level_1.category_definition:
                warnings.append(
                    ImportWarningItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_1_definition"),
                        message="一级分类已存在，导入不会覆盖已有定义",
                    )
                )
            level_2 = self.repo.find_level_2(level_1.id, row.level_2_name) if level_1 else None
            if level_2 and row.level_2_definition.strip() and row.level_2_definition.strip() != level_2.category_definition:
                warnings.append(
                    ImportWarningItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_2_definition"),
                        message="二级分类已存在，导入不会覆盖已有定义",
                    )
                )
            if level_2 and self.repo.find_level_3(level_2.id, row.level_3_name):
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_3_name"),
                        message="同一二级分类下三级分类已存在",
                    )
                )
        return errors, warnings

    def _parse_import_file(
        self, *, content: bytes, filename: str
    ) -> tuple[list[SceneCategoryImportRow], list[ImportErrorItem]]:
        clean_filename = filename.strip().lower()
        if clean_filename and not clean_filename.endswith(".xlsx"):
            return [], [
                ImportErrorItem(row_number=0, field="模板", message="请上传 .xlsx 格式的场景分类导入模板")
            ]
        try:
            frame = pd.read_excel(BytesIO(content), sheet_name=0, dtype=str, keep_default_na=False)
        except Exception as exc:
            return [], [ImportErrorItem(row_number=0, field="模板", message=f"Excel 文件解析失败：{exc}")]

        frame.columns = [str(column).strip().replace("\ufeff", "") for column in frame.columns]
        missing_headers = [header for header in _IMPORT_TEMPLATE_HEADERS if header not in frame.columns]
        if missing_headers:
            return [], [
                ImportErrorItem(
                    row_number=1,
                    field="模板",
                    message=f"模板列缺失：{'、'.join(missing_headers)}",
                )
            ]

        rows: list[SceneCategoryImportRow] = []
        errors: list[ImportErrorItem] = []
        field_labels = dict(_IMPORT_HEADER_BY_FIELD)
        for frame_index, record in frame.iterrows():
            excel_row_number = int(frame_index) + 2
            values = {header: str(record.get(header, "")).strip() for header in _IMPORT_TEMPLATE_HEADERS}
            if not any(values.values()):
                continue
            for header in _IMPORT_REQUIRED_HEADERS:
                if not values[header]:
                    errors.append(
                        ImportErrorItem(row_number=excel_row_number, field=header, message="字段不能为空")
                    )
            project = self.repo.find_project_by_reference(values["所属项目"])
            if project is None and values["所属项目"]:
                errors.append(
                    ImportErrorItem(row_number=excel_row_number, field="所属项目", message="项目不存在")
                )
            rows.append(
                SceneCategoryImportRow(
                    project_id=project.id if project is not None else 0,
                    level_1_name=values["一级分类名称"],
                    level_1_definition=values["一级分类定义"],
                    level_2_name=values["二级分类名称"],
                    level_2_definition=values["二级分类定义"],
                    level_3_name=values["三级分类名称"],
                    level_3_definition=values["三级分类定义"],
                    keywords=values["关键词"],
                    area=values["作用区域"] or AREA_VALUES[0],
                    remark=values["备注"],
                    source_row_number=excel_row_number,
                    source_field_labels=field_labels,
                )
            )
        if not rows:
            errors.append(ImportErrorItem(row_number=0, field="模板", message="导入文件没有可导入的数据行"))
        return rows, errors

    def _import_field_label(self, row: SceneCategoryImportRow, field: str) -> str:
        return row.source_field_labels.get(field, field)

    def _require_project(self, project_id: int) -> Project:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        return project

    def _require_enabled_project(self, project_id: int) -> Project:
        project = self._require_project(project_id)
        if project.status != ProjectStatus.ENABLED.value:
            raise SceneMapError("INVALID_STATE", "项目已停用，不允许维护场景分类")
        return project

    def _require_area(self, area: str) -> None:
        if area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "作用区域不在可选范围内")

    def _require_level_1(self, level_1_id: int) -> SceneCategoryPrimary:
        level_1 = self.repo.get_level_1(level_1_id)
        if level_1 is None:
            raise SceneMapError("NOT_FOUND", "一级分类不存在", status_code=404)
        return level_1

    def _require_level_2(self, level_2_id: int) -> SceneCategorySecondary:
        level_2 = self.repo.get_level_2(level_2_id)
        if level_2 is None:
            raise SceneMapError("NOT_FOUND", "二级分类不存在", status_code=404)
        return level_2

    def _resolve_level_1(
        self,
        project_id: int,
        payload: ParentCategoryInput,
        *,
        reuse: bool,
        actor: ProjectActor,
    ) -> SceneCategoryPrimary:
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
        return self.repo.create_level_1(
            project_id=project_id,
            name=payload.name,
            definition=payload.definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _resolve_level_2(
        self,
        level_1_id: int,
        payload: ParentCategoryInput,
        *,
        reuse: bool,
        actor: ProjectActor,
    ) -> SceneCategorySecondary:
        if payload.mode == "existing":
            if payload.id is None:
                raise SceneMapError("INVALID_PARAM", "请选择二级分类")
            level_2 = self._require_level_2(payload.id)
            if level_2.primary_category_id != level_1_id:
                raise SceneMapError("INVALID_PARAM", "二级分类不属于所选一级分类")
            return level_2
        if not payload.name or not payload.name.strip():
            raise SceneMapError("INVALID_PARAM", "二级分类名称不能为空")
        existing = self.repo.find_level_2(level_1_id, payload.name)
        if existing is not None:
            if reuse:
                return existing
            raise SceneMapError("DUPLICATE", "同一一级分类下二级分类名称不能重复")
        return self.repo.create_level_2(
            level_1_id=level_1_id,
            name=payload.name,
            definition=payload.definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _ensure_level_3_available(self, level_2_id: int, level_3_name: str) -> None:
        if self.repo.find_level_3(level_2_id, level_3_name) is not None:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")

    def _get_or_create_level_1(self, row: SceneCategoryImportRow, *, actor: ProjectActor) -> SceneCategoryPrimary:
        existing = self.repo.find_level_1(row.project_id, row.level_1_name)
        if existing is not None:
            return existing
        return self.repo.create_level_1(
            project_id=row.project_id,
            name=row.level_1_name,
            definition=row.level_1_definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _get_or_create_level_2(
        self, level_1_id: int, row: SceneCategoryImportRow, *, actor: ProjectActor
    ) -> SceneCategorySecondary:
        existing = self.repo.find_level_2(level_1_id, row.level_2_name)
        if existing is not None:
            return existing
        return self.repo.create_level_2(
            level_1_id=level_1_id,
            name=row.level_2_name,
            definition=row.level_2_definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _to_item_from_level_3(self, level_3: SceneCategoryTertiary) -> SceneCategoryItem:
        level_2 = self._require_level_2(level_3.secondary_category_id)
        level_1 = self._require_level_1(level_2.primary_category_id)
        project = self._require_project(level_1.project_id)
        return self._to_item(project, level_1, level_2, level_3)

    def _to_item(
        self,
        project: Project,
        level_1: SceneCategoryPrimary,
        level_2: SceneCategorySecondary,
        level_3: SceneCategoryTertiary,
    ) -> SceneCategoryItem:
        return SceneCategoryItem(
            project_id=project.id,
            project_name=project.project_name,
            project_owner_name=project.owner_name,
            level_1_id=level_1.id,
            level_1_name=level_1.category_name,
            level_1_definition=level_1.category_definition,
            level_2_id=level_2.id,
            level_2_name=level_2.category_name,
            level_2_definition=level_2.category_definition,
            level_3_id=level_3.id,
            level_3_name=level_3.category_name,
            level_3_definition=level_3.category_definition,
            keywords=split_keywords(level_3.keywords_text),
            area=level_3.area,
            remark=level_3.remark,
            created_by_id=level_3.created_by_id,
            created_by=level_3.created_by,
            created_at=level_3.created_at,
            updated_by_id=level_3.updated_by_id,
            updated_by=level_3.updated_by,
            updated_at=level_3.updated_at,
        )

    def _record_scene_audit(
        self,
        item: SceneCategoryItem,
        *,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor: ProjectActor,
        request_context: AuditRequestContext | None,
    ) -> None:
        AuditLogService(self.db).record_operation(
            module_code="information.scene",
            module_name="信息配置-场景信息",
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            target_type="scene_category_purpose",
            target_id=str(item.level_3_id),
            target_code=str(item.level_3_id),
            target_name=f"{item.level_1_name}/{item.level_2_name}/{item.level_3_name}",
            project_id=item.project_id,
            project_name=item.project_name,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
        )
