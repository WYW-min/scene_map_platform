from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import SceneMapError
from app.domains.enums import ProjectStatus
from app.domains.scene_categories import (
    AREA_VALUES,
    CATEGORY_DEFINITION_MAX_LENGTH,
    CATEGORY_KEYWORDS_MAX_LENGTH,
    CATEGORY_NAME_MAX_LENGTH,
    CATEGORY_REMARK_MAX_LENGTH,
    SCENE_CATEGORY_IMPORT_MAX_ROWS,
    join_keywords,
    split_keywords,
)
from app.schemas.imports import ImportErrorItem, ImportWarningItem
from app.schemas.scene_categories import SceneCategoryImportRow
from app.services.imports import (
    build_excel_import_template,
    build_import_result,
    read_excel_import_frame,
)
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.project import ProjectActor
from app.services.scene_category.import_columns import (
    IMPORT_ADDITIONAL_NOTES,
    IMPORT_COLUMNS,
    IMPORT_HEADER_BY_FIELD,
    IMPORT_TEMPLATE_HEADERS,
)

if TYPE_CHECKING:
    from app.services.scene_category.service import SceneCategoryService


class SceneCategoryImportService:
    def __init__(self, owner: SceneCategoryService) -> None:
        self.owner = owner
        self.db = owner.db
        self.repo = owner.repo
        self.code_service = owner.code_service

    @staticmethod
    def build_import_template() -> bytes:
        return build_excel_import_template(
            sheet_title="场景分类导入",
            columns=IMPORT_COLUMNS,
            additional_notes=IMPORT_ADDITIONAL_NOTES,
            note_first_col_width=20,
            note_second_col_width=72,
        )

    def prepare_import_rows(
        self,
        rows: list[SceneCategoryImportRow],
        *,
        project_id: int,
        total_rows: int | None = None,
        progress_callback: Callable[[int], None] | None = None,
    ) -> tuple[dict, list[SceneCategoryImportRow]]:
        if len(rows) > SCENE_CATEGORY_IMPORT_MAX_ROWS:
            raise SceneMapError(
                "INVALID_PARAM",
                f"单次导入最多支持 {SCENE_CATEGORY_IMPORT_MAX_ROWS} 行",
            )
        prepared_rows = [row.model_copy(update={"project_id": project_id}) for row in rows]
        errors, warnings = self._validate_import_rows(
            prepared_rows, progress_callback=progress_callback
        )
        result = self._import_result(
            valid=not errors,
            rows=prepared_rows,
            errors=errors,
            warnings=warnings,
            total_rows=total_rows,
        )
        return result, prepared_rows

    def parse_import_file(
        self,
        *,
        content: bytes,
        filename: str,
        project_id: int,
    ) -> tuple[list[SceneCategoryImportRow], list[ImportErrorItem], int]:
        return self._parse_import_file(
            content=content,
            filename=filename,
            project_id=project_id,
        )

    def commit_import_rows(
        self,
        rows: list[SceneCategoryImportRow],
        *,
        actor: ProjectActor,
        import_job_code: str,
        request_context: AuditRequestContext | None = None,
        progress_callback: Callable[[int], None] | None = None,
        cancel_checker: Callable[[], None] | None = None,
    ) -> dict:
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
                if cancel_checker is not None:
                    cancel_checker()
                project = self.owner._require_project(row.project_id)
                level_1 = self.owner._get_or_create_level_1(project, row, actor=actor)
                level_2 = self.owner._get_or_create_level_2(project, level_1.id, row, actor=actor)
                self.repo.create_level_3(
                    level_2_id=level_2.id,
                    category_code=self.code_service.next_scene_tertiary_code(project.project_code),
                    name=row.level_3_name,
                    definition=row.level_3_definition,
                    keywords_text=join_keywords(row.keywords),
                    area=row.area,
                    remark=row.remark,
                    actor_id=actor.user_id,
                    actor_name=actor.display_name,
                )
                created += 1
                if progress_callback is not None:
                    progress_callback(created)
            if cancel_checker is not None:
                cancel_checker()
            AuditLogService(self.db).record_operation(
                module_code="information.scene",
                module_name="信息配置-场景信息",
                operation_code="scene.import",
                operation_name="批量导入场景分类",
                operation_type="import",
                target_type="import_job",
                target_id=import_job_code,
                target_code=import_job_code,
                target_name=f"场景分类导入 {created} 条",
                actor_id=actor.user_id,
                actor_name=actor.display_name,
                actor_role_codes=actor.role_codes,
                request_context=request_context,
            )
            if cancel_checker is not None:
                cancel_checker()
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "导入数据包含重复场景分类") from exc
        return {"created": created, "import_batch_id": import_job_code}

    def _validate_import_rows(
        self,
        rows: list[SceneCategoryImportRow],
        *,
        progress_callback: Callable[[int], None] | None = None,
    ) -> tuple[list[ImportErrorItem], list[ImportWarningItem]]:
        errors: list[ImportErrorItem] = []
        warnings: list[ImportWarningItem] = []
        path_rows: dict[tuple[int, str, str, str], list[int]] = {}
        for index, row in enumerate(rows, start=1):
            if not self._has_complete_import_path(row):
                continue
            path = self._import_path(row)
            path_rows.setdefault(path, []).append(row.source_row_number or index)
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
            for field in (
                "level_1_name",
                "level_1_definition",
                "level_2_name",
                "level_2_definition",
                "level_3_name",
                "level_3_definition",
            ):
                value = getattr(row, field)
                if not value.strip():
                    errors.append(
                        ImportErrorItem(
                            row_number=row_number,
                            field=self._import_field_label(row, field),
                            message="字段不能为空",
                        )
                    )
            if not split_keywords(row.keywords):
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "keywords"),
                        message="字段不能为空",
                    )
                )
            for field, max_length in self._import_field_limits().items():
                value = getattr(row, field)
                text = join_keywords(value) if field == "keywords" else str(value or "")
                if len(text.strip()) > max_length:
                    errors.append(
                        ImportErrorItem(
                            row_number=row_number,
                            field=self._import_field_label(row, field),
                            message=f"字段不能超过 {max_length} 字",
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
            path = self._import_path(row)
            if self._has_complete_import_path(row) and len(path_rows.get(path, [])) > 1:
                errors.append(
                    ImportErrorItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_3_name"),
                        message="导入文件内路径重复",
                    )
                )
            level_1 = self.repo.find_level_1(row.project_id, row.level_1_name) if project else None
            if (
                level_1
                and row.level_1_definition.strip()
                and row.level_1_definition.strip() != level_1.category_definition
            ):
                warnings.append(
                    ImportWarningItem(
                        row_number=row_number,
                        field=self._import_field_label(row, "level_1_definition"),
                        message="一级分类已存在，导入不会覆盖已有定义",
                    )
                )
            level_2 = self.repo.find_level_2(level_1.id, row.level_2_name) if level_1 else None
            if (
                level_2
                and row.level_2_definition.strip()
                and row.level_2_definition.strip() != level_2.category_definition
            ):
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
            if progress_callback is not None:
                progress_callback(index)
        return errors, warnings

    @staticmethod
    def _import_path(row: SceneCategoryImportRow) -> tuple[int, str, str, str]:
        return (
            row.project_id,
            row.level_1_name.strip().casefold(),
            row.level_2_name.strip().casefold(),
            row.level_3_name.strip().casefold(),
        )

    @staticmethod
    def _has_complete_import_path(row: SceneCategoryImportRow) -> bool:
        return bool(
            row.level_1_name.strip() and row.level_2_name.strip() and row.level_3_name.strip()
        )

    @staticmethod
    def _import_field_limits() -> dict[str, int]:
        return {
            "level_1_name": CATEGORY_NAME_MAX_LENGTH,
            "level_1_definition": CATEGORY_DEFINITION_MAX_LENGTH,
            "level_2_name": CATEGORY_NAME_MAX_LENGTH,
            "level_2_definition": CATEGORY_DEFINITION_MAX_LENGTH,
            "level_3_name": CATEGORY_NAME_MAX_LENGTH,
            "level_3_definition": CATEGORY_DEFINITION_MAX_LENGTH,
            "keywords": CATEGORY_KEYWORDS_MAX_LENGTH,
            "remark": CATEGORY_REMARK_MAX_LENGTH,
        }

    def _import_result(
        self,
        *,
        valid: bool,
        rows: list[SceneCategoryImportRow],
        errors: list[ImportErrorItem],
        warnings: list[ImportWarningItem],
        total_rows: int | None = None,
    ) -> dict:
        return build_import_result(
            valid=valid,
            rows=rows,
            errors=errors,
            warnings=warnings,
            template_headers=IMPORT_TEMPLATE_HEADERS,
            total_rows=total_rows,
        )

    def _parse_import_file(
        self, *, content: bytes, filename: str, project_id: int
    ) -> tuple[list[SceneCategoryImportRow], list[ImportErrorItem], int]:
        parsed = read_excel_import_frame(
            content=content,
            filename=filename,
            template_headers=IMPORT_TEMPLATE_HEADERS,
            template_label="场景分类",
            error_factory=lambda row_number, field, message: ImportErrorItem(
                row_number=row_number,
                field=field,
                message=message,
            ),
        )
        if parsed.errors or parsed.frame is None:
            return [], parsed.errors, parsed.raw_row_count
        if parsed.raw_row_count > SCENE_CATEGORY_IMPORT_MAX_ROWS:
            return (
                [],
                [
                    ImportErrorItem(
                        row_number=0,
                        field="模板",
                        message=f"单次导入最多支持 {SCENE_CATEGORY_IMPORT_MAX_ROWS} 行",
                    )
                ],
                parsed.raw_row_count,
            )
        frame = parsed.frame
        rows: list[SceneCategoryImportRow] = []
        errors: list[ImportErrorItem] = []
        field_labels = dict(IMPORT_HEADER_BY_FIELD)
        for frame_index, record in frame.iterrows():
            excel_row_number = int(frame_index) + 2
            values = {
                header: str(record.get(header, "")).strip() for header in IMPORT_TEMPLATE_HEADERS
            }
            if not any(values.values()):
                continue
            rows.append(
                SceneCategoryImportRow(
                    project_id=project_id,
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
            errors.append(
                ImportErrorItem(row_number=0, field="模板", message="导入文件没有可导入的数据行")
            )
        return rows, errors, parsed.raw_row_count

    @staticmethod
    def _import_field_label(row: SceneCategoryImportRow, field: str) -> str:
        return row.source_field_labels.get(field, field)
