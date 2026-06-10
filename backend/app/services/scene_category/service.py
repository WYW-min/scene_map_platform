from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import (
    FileAssetStatus,
    ProjectStatus,
    SCENE_CATEGORY_STATUS_LABELS,
    SceneCategoryStatus,
)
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
from app.models.files import FileAsset
from app.models.projects import (
    Project,
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)
from app.repositories.file_assets import FileAssetRepository
from app.repositories.scene_categories import SceneCategoryRepository
from app.repositories.scene_categories import SceneCategoryImageRecord
from app.repositories.standard_rules import StandardRuleRepository
from app.schemas.files import SceneCategoryImageItem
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
from app.services.file_assets import (
    ALLOWED_IMAGE_CONTENT_TYPES,
    FileAssetService,
    SceneImageUpload,
    file_asset_url,
)
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.business_codes import BusinessCodeService
from app.services.imports import (
    build_excel_import_template,
    build_import_result,
    read_excel_import_frame,
)
from app.services.project import ProjectActor
from app.services.scene_category.import_columns import (
    IMPORT_ADDITIONAL_NOTES,
    IMPORT_COLUMNS,
    IMPORT_HEADER_BY_FIELD,
    IMPORT_TEMPLATE_HEADERS,
)

SCENE_CATEGORY_IMAGE_MAX_COUNT = 5


class SceneCategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SceneCategoryRepository(db)
        self.file_repo = FileAssetRepository(db)
        self.code_service = BusinessCodeService(db)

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
        status: str | None,
        page: int,
        page_size: int,
    ) -> SceneCategoryList:
        if area is not None and area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "作用区域不在可选范围内")
        if status is not None and status not in SCENE_CATEGORY_STATUS_LABELS:
            raise SceneMapError("INVALID_PARAM", "场景信息状态不在可选范围内")
        clean_page = max(page, 1)
        clean_page_size = min(max(page_size, 1), 200)
        rows, total = self.repo.list_flat(
            project_id=project_id,
            level_1_name=level_1_name,
            level_2_name=level_2_name,
            level_3_name=level_3_name,
            created_by=created_by,
            area=area,
            status=status,
            offset=(clean_page - 1) * clean_page_size,
            limit=clean_page_size,
        )
        image_map = self.repo.list_images_by_tertiary_ids([row.tertiary.id for row in rows])
        items = [
            self._to_item(
                row.project,
                row.primary,
                row.secondary,
                row.tertiary,
                image_records=image_map.get(row.tertiary.id, []),
            )
            for row in rows
        ]
        return SceneCategoryList(items=items, total=total)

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
        image_uploads: list[SceneImageUpload] | None = None,
    ) -> SceneCategoryItem:
        project = self._require_enabled_project(payload.project_id)
        self._require_area(payload.area)
        self._validate_create_payload(payload)
        uploaded_assets: list[FileAsset] = []
        try:
            level_1 = self._resolve_level_1(project, payload.level_1, reuse=False, actor=actor)
            level_2 = self._resolve_level_2(project, level_1.id, payload.level_2, reuse=False, actor=actor)
            self._ensure_level_3_available(level_2.id, payload.level_3_name)
            purpose = self.repo.create_level_3(
                level_2_id=level_2.id,
                category_code=self.code_service.next_scene_tertiary_code(project.project_code),
                name=payload.level_3_name,
                definition=payload.level_3_definition,
                keywords_text=join_keywords(payload.keywords),
                area=payload.area,
                remark=payload.remark,
                actor_id=actor.user_id,
                actor_name=actor.display_name,
            )
            uploaded_assets = self._create_uploaded_image_assets(
                image_uploads or [],
                actor=actor,
            )
            self._replace_level_3_images(
                purpose.id,
                payload.image_file_codes,
                actor=actor,
                uploaded_assets=uploaded_assets,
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
            object_keys = self._uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._delete_uploaded_image_object_keys(object_keys)
            raise SceneMapError("DUPLICATE", "场景分类名称重复") from exc
        except Exception:
            object_keys = self._uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._delete_uploaded_image_object_keys(object_keys)
            raise
        return item

    def update_level_3(
        self,
        level_3_id: int,
        payload: SceneCategoryUpdate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
        image_uploads: list[SceneImageUpload] | None = None,
    ) -> SceneCategoryItem:
        self._require_area(payload.area)
        self._validate_update_payload(payload)
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        duplicate = self.repo.find_level_3(level_3.secondary_category_id, payload.level_3_name)
        if duplicate is not None and duplicate.id != level_3_id:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")
        if self._is_level_3_update_noop(level_3, payload, image_uploads or []):
            return self._to_item_from_level_3(level_3)
        uploaded_assets: list[FileAsset] = []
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
            uploaded_assets = self._create_uploaded_image_assets(
                image_uploads or [],
                actor=actor,
            )
            self._replace_level_3_images(
                level_3.id,
                payload.image_file_codes,
                actor=actor,
                uploaded_assets=uploaded_assets,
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
            object_keys = self._uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._delete_uploaded_image_object_keys(object_keys)
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复") from exc
        except Exception:
            object_keys = self._uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._delete_uploaded_image_object_keys(object_keys)
            raise
        return item

    def online_level_3(
        self,
        level_3_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> SceneCategoryItem:
        return self._set_level_3_status(
            level_3_id,
            status=SceneCategoryStatus.OFFICIAL.value,
            operation_code="scene.online",
            operation_name="上线场景信息",
            operation_type="publish",
            actor=actor,
            request_context=request_context,
        )

    def offline_level_3(
        self,
        level_3_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> SceneCategoryItem:
        return self._set_level_3_status(
            level_3_id,
            status=SceneCategoryStatus.DRAFT.value,
            operation_code="scene.offline",
            operation_name="下线场景信息",
            operation_type="offline",
            actor=actor,
            request_context=request_context,
        )

    def _set_level_3_status(
        self,
        level_3_id: int,
        *,
        status: str,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor: ProjectActor,
        request_context: AuditRequestContext | None,
    ) -> SceneCategoryItem:
        level_3 = self.repo.get_level_3(level_3_id)
        if level_3 is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        if level_3.status != status:
            self.repo.update_level_3_status(
                level_3,
                status=status,
                actor_id=actor.user_id,
                actor_name=actor.display_name,
            )
        item = self._to_item_from_level_3(level_3)
        self._record_scene_audit(
            item,
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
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
        self._replace_level_3_images(level_3.id, [], actor=actor)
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

    def _is_level_3_update_noop(
        self,
        level_3: SceneCategoryTertiary,
        payload: SceneCategoryUpdate,
        image_uploads: list[SceneImageUpload],
    ) -> bool:
        if image_uploads:
            return False
        current_image_codes = [
            record.file_asset.file_code
            for record in self.repo.list_images_by_tertiary_ids([level_3.id]).get(level_3.id, [])
        ]
        return (
            level_3.category_name == payload.level_3_name.strip()
            and level_3.category_definition == payload.level_3_definition.strip()
            and level_3.keywords_text == join_keywords(payload.keywords)
            and level_3.area == payload.area
            and level_3.remark == payload.remark.strip()
            and current_image_codes == list(payload.image_file_codes)
        )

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
        errors, warnings = self._validate_import_rows(prepared_rows, progress_callback=progress_callback)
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
                project = self._require_project(row.project_id)
                level_1 = self._get_or_create_level_1(project, row, actor=actor)
                level_2 = self._get_or_create_level_2(project, level_1.id, row, actor=actor)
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
            row.level_1_name.strip()
            and row.level_2_name.strip()
            and row.level_3_name.strip()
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
            values = {header: str(record.get(header, "")).strip() for header in IMPORT_TEMPLATE_HEADERS}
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
            errors.append(ImportErrorItem(row_number=0, field="模板", message="导入文件没有可导入的数据行"))
        return rows, errors, parsed.raw_row_count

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

    def _validate_create_payload(self, payload: SceneCategoryCreate) -> None:
        if payload.level_1.mode == "new":
            self._require_text(payload.level_1.definition, "一级分类定义")
            self._validate_text_length(payload.level_1.name or "", "一级分类名称", CATEGORY_NAME_MAX_LENGTH)
            self._validate_text_length(
                payload.level_1.definition,
                "一级分类定义",
                CATEGORY_DEFINITION_MAX_LENGTH,
            )
        if payload.level_2.mode == "new":
            self._require_text(payload.level_2.definition, "二级分类定义")
            self._validate_text_length(payload.level_2.name or "", "二级分类名称", CATEGORY_NAME_MAX_LENGTH)
            self._validate_text_length(
                payload.level_2.definition,
                "二级分类定义",
                CATEGORY_DEFINITION_MAX_LENGTH,
            )
        self._validate_common_level_3_fields(
            name=payload.level_3_name,
            definition=payload.level_3_definition,
            keywords=payload.keywords,
            remark=payload.remark,
        )

    def _validate_update_payload(self, payload: SceneCategoryUpdate) -> None:
        self._validate_common_level_3_fields(
            name=payload.level_3_name,
            definition=payload.level_3_definition,
            keywords=payload.keywords,
            remark=payload.remark,
        )

    def _resolve_image_assets(self, file_codes: list[str]) -> list[FileAsset]:
        clean_codes = [str(code or "").strip() for code in file_codes if str(code or "").strip()]
        if len(clean_codes) > SCENE_CATEGORY_IMAGE_MAX_COUNT:
            raise SceneMapError("INVALID_PARAM", "场景图片最多上传 5 张")
        if len(set(clean_codes)) != len(clean_codes):
            raise SceneMapError("INVALID_PARAM", "场景图片不能重复")
        assets_by_code = self.file_repo.list_by_codes(clean_codes)
        assets: list[FileAsset] = []
        for file_code in clean_codes:
            asset = assets_by_code.get(file_code)
            if asset is None or asset.status != FileAssetStatus.ACTIVE.value:
                raise SceneMapError(
                    "INVALID_PARAM",
                    f"场景图片不存在或已删除：{file_code}",
                )
            if asset.content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
                raise SceneMapError(
                    "INVALID_PARAM",
                    f"文件不是支持的场景图片：{file_code}",
                )
            assets.append(asset)
        return assets

    def _replace_level_3_images(
        self,
        level_3_id: int,
        file_codes: list[str],
        *,
        actor: ProjectActor,
        uploaded_assets: list[FileAsset] | None = None,
    ) -> None:
        uploaded_assets = uploaded_assets or []
        assets = self._resolve_image_assets(file_codes)
        if len(assets) + len(uploaded_assets) > SCENE_CATEGORY_IMAGE_MAX_COUNT:
            raise SceneMapError("INVALID_PARAM", "场景图片最多上传 5 张")
        assets = assets + uploaded_assets
        removed_file_asset_ids = self.repo.replace_level_3_images(
            level_3_id=level_3_id,
            file_assets=assets,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )
        self.file_repo.mark_bound(assets)
        self.file_repo.touch_by_ids(removed_file_asset_ids)

    def _create_uploaded_image_assets(
        self,
        image_uploads: list[SceneImageUpload],
        *,
        actor: ProjectActor,
    ) -> list[FileAsset]:
        if not image_uploads:
            return []
        assets: list[FileAsset] = []
        service = FileAssetService(self.db)
        try:
            for upload in image_uploads:
                assets.append(service.create_scene_image_asset(upload=upload, actor=actor))
        except Exception:
            self._delete_uploaded_image_objects(assets)
            raise
        return assets

    def _delete_uploaded_image_objects(self, assets: list[FileAsset]) -> None:
        self._delete_uploaded_image_object_keys(self._uploaded_image_object_keys(assets))

    @staticmethod
    def _uploaded_image_object_keys(assets: list[FileAsset]) -> list[str]:
        return [asset.object_key for asset in assets]

    def _delete_uploaded_image_object_keys(self, object_keys: list[str]) -> None:
        if not object_keys:
            return
        service = FileAssetService(self.db)
        for object_key in object_keys:
            service.storage.delete_object(object_key)

    def _validate_common_level_3_fields(
        self,
        *,
        name: str,
        definition: str,
        keywords: str | list[str],
        remark: str,
    ) -> None:
        self._require_text(name, "三级分类名称")
        self._require_text(definition, "三级分类定义")
        if not split_keywords(keywords):
            raise SceneMapError("INVALID_PARAM", "场景关键词不能为空")
        self._validate_text_length(name, "三级分类名称", CATEGORY_NAME_MAX_LENGTH)
        self._validate_text_length(definition, "三级分类定义", CATEGORY_DEFINITION_MAX_LENGTH)
        self._validate_text_length(join_keywords(keywords), "场景关键词", CATEGORY_KEYWORDS_MAX_LENGTH)
        self._validate_text_length(remark, "备注", CATEGORY_REMARK_MAX_LENGTH)

    @staticmethod
    def _require_text(value: str | None, label: str) -> None:
        if not (value or "").strip():
            raise SceneMapError("INVALID_PARAM", f"{label}不能为空")

    @staticmethod
    def _validate_text_length(value: str, label: str, max_length: int) -> None:
        if len((value or "").strip()) > max_length:
            raise SceneMapError("INVALID_PARAM", f"{label}不能超过 {max_length} 字")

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
        project: Project,
        payload: ParentCategoryInput,
        *,
        reuse: bool,
        actor: ProjectActor,
    ) -> SceneCategoryPrimary:
        if payload.mode == "existing":
            if payload.id is None:
                raise SceneMapError("INVALID_PARAM", "请选择一级分类")
            level_1 = self._require_level_1(payload.id)
            if level_1.project_id != project.id:
                raise SceneMapError("INVALID_PARAM", "一级分类不属于所选项目")
            return level_1
        if not payload.name or not payload.name.strip():
            raise SceneMapError("INVALID_PARAM", "一级分类名称不能为空")
        existing = self.repo.find_level_1(project.id, payload.name)
        if existing is not None:
            if reuse:
                return existing
            raise SceneMapError("DUPLICATE", "同一项目下一级分类名称不能重复")
        return self.repo.create_level_1(
            project_id=project.id,
            category_code=self.code_service.next_scene_primary_code(project.project_code),
            name=payload.name,
            definition=payload.definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _resolve_level_2(
        self,
        project: Project,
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
            category_code=self.code_service.next_scene_secondary_code(project.project_code),
            name=payload.name,
            definition=payload.definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _ensure_level_3_available(self, level_2_id: int, level_3_name: str) -> None:
        if self.repo.find_level_3(level_2_id, level_3_name) is not None:
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复")

    def _get_or_create_level_1(
        self,
        project: Project,
        row: SceneCategoryImportRow,
        *,
        actor: ProjectActor,
    ) -> SceneCategoryPrimary:
        existing = self.repo.find_level_1(project.id, row.level_1_name)
        if existing is not None:
            return existing
        return self.repo.create_level_1(
            project_id=project.id,
            category_code=self.code_service.next_scene_primary_code(project.project_code),
            name=row.level_1_name,
            definition=row.level_1_definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _get_or_create_level_2(
        self,
        project: Project,
        level_1_id: int,
        row: SceneCategoryImportRow,
        *,
        actor: ProjectActor,
    ) -> SceneCategorySecondary:
        existing = self.repo.find_level_2(level_1_id, row.level_2_name)
        if existing is not None:
            return existing
        return self.repo.create_level_2(
            level_1_id=level_1_id,
            category_code=self.code_service.next_scene_secondary_code(project.project_code),
            name=row.level_2_name,
            definition=row.level_2_definition,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )

    def _to_item_from_level_3(self, level_3: SceneCategoryTertiary) -> SceneCategoryItem:
        level_2 = self._require_level_2(level_3.secondary_category_id)
        level_1 = self._require_level_1(level_2.primary_category_id)
        project = self._require_project(level_1.project_id)
        image_map = self.repo.list_images_by_tertiary_ids([level_3.id])
        return self._to_item(
            project,
            level_1,
            level_2,
            level_3,
            image_records=image_map.get(level_3.id, []),
        )

    def _to_item(
        self,
        project: Project,
        level_1: SceneCategoryPrimary,
        level_2: SceneCategorySecondary,
        level_3: SceneCategoryTertiary,
        image_records: list[SceneCategoryImageRecord] | None = None,
    ) -> SceneCategoryItem:
        return SceneCategoryItem(
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            project_owner_name=project.owner_name,
            level_1_id=level_1.id,
            level_1_code=level_1.category_code,
            level_1_name=level_1.category_name,
            level_1_definition=level_1.category_definition,
            level_2_id=level_2.id,
            level_2_code=level_2.category_code,
            level_2_name=level_2.category_name,
            level_2_definition=level_2.category_definition,
            level_3_id=level_3.id,
            level_3_code=level_3.category_code,
            level_3_name=level_3.category_name,
            level_3_definition=level_3.category_definition,
            keywords=split_keywords(level_3.keywords_text),
            area=level_3.area,
            status=level_3.status,
            status_label=SCENE_CATEGORY_STATUS_LABELS.get(level_3.status, level_3.status),
            remark=level_3.remark,
            created_by_id=level_3.created_by_id,
            created_by=level_3.created_by,
            created_at=level_3.created_at,
            updated_by_id=level_3.updated_by_id,
            updated_by=level_3.updated_by,
            updated_at=level_3.updated_at,
            images=[
                SceneCategoryImageItem(
                    file_code=record.file_asset.file_code,
                    url=file_asset_url(record.file_asset.file_code),
                    original_filename=record.file_asset.original_filename,
                    content_type=record.file_asset.content_type,
                    file_size_bytes=record.file_asset.file_size_bytes,
                    sort_order=record.image.sort_order,
                )
                for record in (image_records or [])
            ],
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
            target_code=item.level_3_code,
            target_name=f"{item.level_1_name}/{item.level_2_name}/{item.level_3_name}",
            project_id=item.project_id,
            project_name=item.project_name,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
        )
