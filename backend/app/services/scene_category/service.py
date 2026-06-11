from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import (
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
from app.schemas.imports import ImportErrorItem, ImportWarningItem
from app.schemas.scene_categories import (
    CategoryCandidate,
    ParentCategoryInput,
    ProjectOption,
    SceneCategoryCreate,
    SceneCategoryImportRow,
    SceneCategoryItem,
    SceneCategoryList,
    SceneCategoryUpdate,
)
from app.services.file_assets import (
    SceneImageUpload,
    file_asset_url,
)
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.business_codes import BusinessCodeService
from app.services.project import ProjectActor
from app.services.scene_category.images import SceneCategoryImageService
from app.services.scene_category.imports import SceneCategoryImportService


class SceneCategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SceneCategoryRepository(db)
        self.file_repo = FileAssetRepository(db)
        self.code_service = BusinessCodeService(db)

    def _import_service(self) -> SceneCategoryImportService:
        return SceneCategoryImportService(self)

    def _image_service(self) -> SceneCategoryImageService:
        return SceneCategoryImageService(
            self.db,
            scene_repo=self.repo,
            file_repo=self.file_repo,
        )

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
            CategoryCandidate(
                id=item.id, name=item.category_name, definition=item.category_definition
            )
            for item in self.repo.list_level_1(project_id)
        ]

    def list_level_2(self, level_1_id: int) -> list[CategoryCandidate]:
        self._require_level_1(level_1_id)
        return [
            CategoryCandidate(
                id=item.id, name=item.category_name, definition=item.category_definition
            )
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
            level_2 = self._resolve_level_2(
                project, level_1.id, payload.level_2, reuse=False, actor=actor
            )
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
            uploaded_assets = self._image_service().create_uploaded_image_assets(
                image_uploads or [],
                actor=actor,
            )
            self._image_service().replace_level_3_images(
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
            object_keys = self._image_service().uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._image_service().delete_uploaded_image_object_keys(object_keys)
            raise SceneMapError("DUPLICATE", "场景分类名称重复") from exc
        except Exception:
            object_keys = self._image_service().uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._image_service().delete_uploaded_image_object_keys(object_keys)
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
            uploaded_assets = self._image_service().create_uploaded_image_assets(
                image_uploads or [],
                actor=actor,
            )
            self._image_service().replace_level_3_images(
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
            object_keys = self._image_service().uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._image_service().delete_uploaded_image_object_keys(object_keys)
            raise SceneMapError("DUPLICATE", "同一二级分类下三级分类名称不能重复") from exc
        except Exception:
            object_keys = self._image_service().uploaded_image_object_keys(uploaded_assets)
            self.db.rollback()
            self._image_service().delete_uploaded_image_object_keys(object_keys)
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
        self.repo.soft_delete_level_3(
            level_3, actor_id=actor.user_id, actor_name=actor.display_name
        )
        self._image_service().replace_level_3_images(level_3.id, [], actor=actor)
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
        return SceneCategoryImportService.build_import_template()

    def prepare_import_rows(
        self,
        rows: list[SceneCategoryImportRow],
        *,
        project_id: int,
        total_rows: int | None = None,
        progress_callback: Callable[[int], None] | None = None,
    ) -> tuple[dict, list[SceneCategoryImportRow]]:
        return self._import_service().prepare_import_rows(
            rows,
            project_id=project_id,
            total_rows=total_rows,
            progress_callback=progress_callback,
        )

    def parse_import_file(
        self,
        *,
        content: bytes,
        filename: str,
        project_id: int,
    ) -> tuple[list[SceneCategoryImportRow], list[ImportErrorItem], int]:
        return self._import_service().parse_import_file(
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
        return self._import_service().commit_import_rows(
            rows,
            actor=actor,
            import_job_code=import_job_code,
            request_context=request_context,
            progress_callback=progress_callback,
            cancel_checker=cancel_checker,
        )

    def _import_result(
        self,
        *,
        valid: bool,
        rows: list[SceneCategoryImportRow],
        errors: list[ImportErrorItem],
        warnings: list[ImportWarningItem],
        total_rows: int | None = None,
    ) -> dict:
        return self._import_service()._import_result(
            valid=valid,
            rows=rows,
            errors=errors,
            warnings=warnings,
            total_rows=total_rows,
        )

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
            self._validate_text_length(
                payload.level_1.name or "", "一级分类名称", CATEGORY_NAME_MAX_LENGTH
            )
            self._validate_text_length(
                payload.level_1.definition,
                "一级分类定义",
                CATEGORY_DEFINITION_MAX_LENGTH,
            )
        if payload.level_2.mode == "new":
            self._require_text(payload.level_2.definition, "二级分类定义")
            self._validate_text_length(
                payload.level_2.name or "", "二级分类名称", CATEGORY_NAME_MAX_LENGTH
            )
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
        self._validate_text_length(
            join_keywords(keywords), "场景关键词", CATEGORY_KEYWORDS_MAX_LENGTH
        )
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
