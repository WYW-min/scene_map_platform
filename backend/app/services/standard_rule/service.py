from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import (
    STANDARD_RULE_STATUS_LABELS,
    STANDARD_RULE_TYPE_LABELS,
    ProjectStatus,
    SceneCategoryStatus,
    StandardRuleStatus,
)
from app.domains.scene_categories import AREA_VALUES
from app.domains.standard_rules import (
    build_logic_expression,
    logic_relation_label,
    make_version_label,
    normalize_field_kind,
    normalize_logic_relation,
    normalize_rule_type,
    operators_for_field_type,
    validate_compare_value,
)
from app.models.logs import AuditOperationLog
from app.models.projects import Project
from app.models.rules import StandardRule, StandardRuleItem, StandardRuleVersion
from app.repositories.standard_rules import (
    RuleCategoryPathRecord,
    StandardRuleFlatRecord,
    StandardRuleRepository,
)
from app.schemas.projects import DataSourceField
from app.schemas.standard_rules import (
    ImportErrorItem,
    RuleCategoryPath,
    RuleFieldCandidate,
    RuleStatusFilterOption,
    StandardRuleCreate,
    StandardRuleDetail,
    StandardRuleFilterOptions,
    StandardRuleImportRow,
    StandardRuleItem as StandardRuleItemSchema,
    StandardRuleItemPayload,
    StandardRuleList,
    StandardRuleListItem,
    StandardRuleOperationHistory,
    StandardRuleUpdate,
    StandardRuleVersionSummary,
)
from app.services.platform.audit_logs import AuditRequestContext
from app.services.business_codes import BusinessCodeService
from app.services.project import ProjectActor, ProjectService
from app.services.standard_rule.audit import record_rule_audit, rule_operation
from app.services.standard_rule.imports import StandardRuleImportService
from app.services.standard_rule.items import NormalizedRuleItem, snapshot_to_normalized_items


class StandardRuleService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = StandardRuleRepository(db)
        self.code_service = BusinessCodeService(db)

    def list_category_paths(self, project_id: int) -> list[RuleCategoryPath]:
        self._require_enabled_project(project_id)
        return [
            self._to_category_path(item)
            for item in self.repo.list_category_paths(project_id, official_only=True)
        ]

    def list_field_candidates(self, project_id: int) -> list[RuleFieldCandidate]:
        self._require_enabled_project(project_id)
        fields = ProjectService(self.db).list_project_source_fields(project_id)
        return [
            RuleFieldCandidate(
                source_field_name=item.source_field_name,
                field_type=item.field_type,
                default_label=item.default_label,
                field_kind=normalize_field_kind(item.field_type),
                operators=list(operators_for_field_type(item.field_type)),
            )
            for item in fields
        ]

    def list_filter_options(self, project_id: int) -> StandardRuleFilterOptions:
        self._require_enabled_project(project_id)
        values = self.repo.list_rule_filter_values(project_id)
        statuses = [
            RuleStatusFilterOption(
                status=status,
                status_label=STANDARD_RULE_STATUS_LABELS.get(status, status),
            )
            for status in values.statuses
            if status in STANDARD_RULE_STATUS_LABELS
        ]
        return StandardRuleFilterOptions(
            rule_names=values.rule_names,
            created_by=values.created_by,
            statuses=statuses,
            category_paths=[
                self._to_category_path(item)
                for item in self.repo.list_rule_filter_category_paths(project_id)
            ],
        )

    def list_rules(
        self,
        *,
        project_id: int,
        level_1_id: int | None,
        level_2_id: int | None,
        level_3_id: int | None,
        area: str | None,
        status: str | None,
        created_by: str | None,
        keyword: str | None,
        page: int,
        page_size: int,
    ) -> StandardRuleList:
        if status and status not in STANDARD_RULE_STATUS_LABELS:
            raise SceneMapError("INVALID_PARAM", "规则状态不在可选范围内")
        if area and area not in AREA_VALUES:
            raise SceneMapError("INVALID_PARAM", "地域不在可选范围内")
        self._require_project(project_id)
        offset = max(page - 1, 0) * page_size
        rows, total = self.repo.list_rules(
            project_id=project_id,
            level_1_id=level_1_id,
            level_2_id=level_2_id,
            level_3_id=level_3_id,
            area=area,
            status=status,
            created_by=created_by,
            keyword=keyword,
            offset=offset,
            limit=page_size,
        )
        return StandardRuleList(items=[self._to_list_item(row) for row in rows], total=total)

    def get_rule_detail(self, rule_id: int) -> StandardRuleDetail:
        record = self._require_rule_flat(rule_id)
        base = self._to_list_item(record).model_dump()
        current_items = self._items_for_version(record.current_version)
        versions = [self._to_version_summary(item) for item in self.repo.list_versions(rule_id)]
        history = [
            self._to_operation_history(item) for item in self.repo.list_operation_history(rule_id)
        ]
        return StandardRuleDetail(
            **base,
            current_items=current_items,
            versions=versions,
            operation_history=history,
        )

    def create_rule(
        self,
        payload: StandardRuleCreate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> StandardRuleDetail:
        project = self._require_enabled_project(payload.project_id)
        category_path = self._require_category_path(
            payload.tertiary_category_id, project_id=project.id
        )
        self._require_category_official(category_path)
        rule_type = normalize_rule_type(payload.rule_type)
        if self.repo.find_rule_by_name(project_id=project.id, rule_name=payload.rule_name):
            raise SceneMapError("DUPLICATE", "同一项目下规则名称不能重复")
        items = self._normalize_rule_items(project.id, payload.items)
        rule = StandardRule(
            project_id=project.id,
            tertiary_category_id=category_path.tertiary.id,
            rule_code=self.code_service.next_standard_rule_code(project.project_code),
            rule_name=payload.rule_name.strip(),
            rule_type=rule_type,
            status=StandardRuleStatus.UNPUBLISHED.value,
            current_version_id=None,
            reference_text=payload.reference_text.strip(),
            is_deleted=False,
            created_by_id=actor.user_id,
            created_by=actor.display_name,
            updated_by_id=actor.user_id,
            updated_by=actor.display_name,
        )
        try:
            self.repo.add_rule(rule)
            version = self._create_version(rule, version_no=1, items=items, actor=actor)
            rule.current_version_id = version.id
            if payload.publish:
                self._set_rule_active(rule, actor=actor)
            record_rule_audit(
                self.db,
                rule,
                project,
                operation=rule_operation(
                    operation_code="rule.create",
                    operation_name="新建标准规则",
                    operation_type="create",
                ),
                actor=actor,
                request_context=request_context,
            )
            if payload.publish:
                record_rule_audit(
                    self.db,
                    rule,
                    project,
                    operation=rule_operation(
                        operation_code="rule.publish",
                        operation_name="发布标准规则",
                        operation_type="publish",
                    ),
                    actor=actor,
                    request_context=request_context,
                )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "标准规则名称或规则项排序重复") from exc
        return self.get_rule_detail(rule.id)

    def update_rule(
        self,
        rule_id: int,
        payload: StandardRuleUpdate,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> StandardRuleDetail:
        record = self._require_rule_flat(rule_id)
        rule = record.rule
        if payload.project_id != rule.project_id:
            raise SceneMapError("INVALID_PARAM", "标准规则不允许变更所属项目")
        project = self._require_enabled_project(rule.project_id)
        category_path = self._require_category_path(
            payload.tertiary_category_id, project_id=project.id
        )
        if payload.tertiary_category_id != rule.tertiary_category_id:
            self._require_category_official(category_path)
        duplicate = self.repo.find_rule_by_name(project_id=project.id, rule_name=payload.rule_name)
        if duplicate is not None and duplicate.id != rule_id:
            raise SceneMapError("DUPLICATE", "同一项目下规则名称不能重复")
        items = self._normalize_rule_items(project.id, payload.items)
        next_rule_type = normalize_rule_type(payload.rule_type)
        next_reference_text = payload.reference_text.strip()
        next_rule_name = payload.rule_name.strip()
        next_tertiary_category_id = category_path.tertiary.id
        if self._is_update_noop(
            rule,
            tertiary_category_id=next_tertiary_category_id,
            rule_name=next_rule_name,
            rule_type=next_rule_type,
            reference_text=next_reference_text,
            items=items,
            current_version=record.current_version,
        ):
            return self.get_rule_detail(rule.id)
        try:
            rule.tertiary_category_id = next_tertiary_category_id
            rule.rule_name = next_rule_name
            rule.rule_type = next_rule_type
            rule.reference_text = next_reference_text
            rule.updated_by_id = actor.user_id
            rule.updated_by = actor.display_name
            version = self._create_version(
                rule,
                version_no=self.repo.next_version_no(rule.id),
                items=items,
                actor=actor,
            )
            rule.current_version_id = version.id
            record_rule_audit(
                self.db,
                rule,
                project,
                operation=rule_operation(
                    operation_code="rule.update",
                    operation_name="编辑标准规则",
                    operation_type="update",
                ),
                actor=actor,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "标准规则名称或规则项排序重复") from exc
        return self.get_rule_detail(rule.id)

    def _is_update_noop(
        self,
        rule: StandardRule,
        *,
        tertiary_category_id: int,
        rule_name: str,
        rule_type: str,
        reference_text: str,
        items: list[NormalizedRuleItem],
        current_version: StandardRuleVersion | None,
    ) -> bool:
        if (
            rule.tertiary_category_id != tertiary_category_id
            or rule.rule_name != rule_name
            or rule.rule_type != rule_type
            or rule.reference_text != reference_text
        ):
            return False
        current_snapshot = current_version.rule_items_snapshot if current_version else []
        next_snapshot = [
            item.to_snapshot() for item in sorted(items, key=lambda row: row.sort_order)
        ]
        return current_snapshot == next_snapshot

    def publish_rule(
        self,
        rule_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        record = self._require_rule_flat(rule_id)
        rule = record.rule
        if rule.status not in (
            StandardRuleStatus.UNPUBLISHED.value,
            StandardRuleStatus.OFFLINE.value,
        ):
            raise SceneMapError("INVALID_STATE", "仅未发布或已下线规则允许发布")
        if rule.current_version_id is None:
            raise SceneMapError("INVALID_STATE", "标准规则缺少当前版本，不能发布")
        items = self.repo.list_items(rule.current_version_id)
        if not items:
            raise SceneMapError("INVALID_STATE", "标准规则缺少规则项，不能发布")
        self._ensure_weight_total([item.weight for item in items])
        project = self._require_enabled_project(rule.project_id)
        self._set_rule_active(rule, actor=actor)
        rule.updated_by_id = actor.user_id
        rule.updated_by = actor.display_name
        record_rule_audit(
            self.db,
            rule,
            project,
            operation=rule_operation(
                operation_code="rule.publish",
                operation_name="发布标准规则",
                operation_type="publish",
            ),
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
        return {"status": rule.status, "status_label": STANDARD_RULE_STATUS_LABELS[rule.status]}

    def offline_rule(
        self,
        rule_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        record = self._require_rule_flat(rule_id)
        rule = record.rule
        if rule.status != StandardRuleStatus.ACTIVE.value:
            raise SceneMapError("INVALID_STATE", "仅生效中规则允许下线")
        project = self._require_project(rule.project_id)
        rule.status = StandardRuleStatus.OFFLINE.value
        rule.offline_by_id = actor.user_id
        rule.offline_by = actor.display_name
        rule.offline_at = self._now()
        rule.updated_by_id = actor.user_id
        rule.updated_by = actor.display_name
        record_rule_audit(
            self.db,
            rule,
            project,
            operation=rule_operation(
                operation_code="rule.offline",
                operation_name="下线标准规则",
                operation_type="offline",
            ),
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
        return {"status": rule.status, "status_label": STANDARD_RULE_STATUS_LABELS[rule.status]}

    def delete_rule(
        self,
        rule_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str | bool]:
        record = self._require_rule_flat(rule_id)
        rule = record.rule
        project = self._require_project(rule.project_id)
        if rule.status == StandardRuleStatus.ACTIVE.value:
            raise SceneMapError("INVALID_STATE", "生效中规则不可删除，请先下线")
        if rule.status == StandardRuleStatus.UNPUBLISHED.value:
            record_rule_audit(
                self.db,
                rule,
                project,
                operation=rule_operation(
                    operation_code="rule.delete",
                    operation_name="删除未发布标准规则",
                    operation_type="delete",
                ),
                actor=actor,
                request_context=request_context,
            )
            self.repo.delete_rule(rule)
            self.db.commit()
            return {"deleted": True, "delete_mode": "hard"}
        rule.is_deleted = True
        rule.updated_by_id = actor.user_id
        rule.updated_by = actor.display_name
        record_rule_audit(
            self.db,
            rule,
            project,
            operation=rule_operation(
                operation_code="rule.delete",
                operation_name="删除已下线标准规则",
                operation_type="delete",
            ),
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
        return {"deleted": True, "delete_mode": "soft"}

    @staticmethod
    def build_import_template() -> bytes:
        return StandardRuleImportService.build_import_template()

    def _import_service(self) -> StandardRuleImportService:
        return StandardRuleImportService(self)

    def parse_import_file(self, *, content: bytes, filename: str):
        return self._import_service().parse_import_file(content=content, filename=filename)

    def prepare_import_rows(
        self,
        rows: list[StandardRuleImportRow],
        *,
        project_id: int,
        total_rows: int | None = None,
        parse_errors: list[ImportErrorItem] | None = None,
        progress_callback=None,
    ):
        return self._import_service().prepare_import_rows(
            rows,
            project_id=project_id,
            total_rows=total_rows,
            parse_errors=parse_errors,
            progress_callback=progress_callback,
        )

    def commit_import_rows(
        self,
        rows: list[StandardRuleImportRow],
        *,
        actor: ProjectActor,
        import_job_code: str,
        request_context: AuditRequestContext | None = None,
        progress_callback=None,
        cancel_checker=None,
    ) -> dict:
        return self._import_service().commit_import_rows(
            rows,
            actor=actor,
            import_job_code=import_job_code,
            request_context=request_context,
            progress_callback=progress_callback,
            cancel_checker=cancel_checker,
        )

    def _normalize_rule_items(
        self,
        project_id: int,
        payload_items: list[StandardRuleItemPayload],
        *,
        source_fields_by_name: dict[str, DataSourceField] | None = None,
    ) -> list[NormalizedRuleItem]:
        source_fields = source_fields_by_name
        if source_fields is None:
            source_fields = {
                item.source_field_name: item
                for item in ProjectService(self.db).list_project_source_fields(project_id)
            }
        normalized: list[NormalizedRuleItem] = []
        orders = [item.sort_order for item in payload_items]
        if sorted(orders) != list(range(1, len(orders) + 1)):
            raise SceneMapError("INVALID_PARAM", "规则项排序必须从1开始连续")
        for index, item in enumerate(sorted(payload_items, key=lambda row: row.sort_order)):
            item_error_prefix = f"第 {item.sort_order} 条规则项："
            source_field_name = item.source_field_name.strip()
            if not source_field_name:
                raise SceneMapError("INVALID_PARAM", f"{item_error_prefix}请选择规则项字段")
            field = source_fields.get(source_field_name)
            if field is None:
                raise SceneMapError(
                    "INVALID_PARAM", f"{item_error_prefix}规则项字段不属于当前项目依赖数据源"
                )
            try:
                compare_value, compare_value_end = validate_compare_value(
                    field_type=field.field_type,
                    operator=item.operator,
                    compare_value=item.compare_value,
                    compare_value_end=item.compare_value_end,
                )
            except SceneMapError as exc:
                raise SceneMapError(
                    exc.code,
                    f"{item_error_prefix}{exc.message}",
                    data=exc.data,
                    status_code=exc.status_code,
                ) from exc
            try:
                logic_relation = normalize_logic_relation(item.logic_relation)
            except SceneMapError as exc:
                raise SceneMapError(
                    exc.code,
                    f"{item_error_prefix}{exc.message}",
                    data=exc.data,
                    status_code=exc.status_code,
                ) from exc
            if index < len(payload_items) - 1 and not logic_relation:
                raise SceneMapError(
                    "INVALID_PARAM", f"{item_error_prefix}请选择与下一条规则项的连接关系"
                )
            if index == len(payload_items) - 1:
                logic_relation = ""
            normalized.append(
                NormalizedRuleItem(
                    sort_order=item.sort_order,
                    source_field_name=field.source_field_name,
                    field_type=field.field_type,
                    field_label=(
                        item.field_label or field.default_label or field.source_field_name
                    ).strip(),
                    operator=item.operator.strip(),
                    compare_value=compare_value,
                    compare_value_end=compare_value_end,
                    weight=item.weight,
                    logic_relation=logic_relation,
                    remark=item.remark.strip(),
                )
            )
        self._ensure_weight_total([item.weight for item in normalized])
        return normalized

    def _ensure_weight_total(self, weights: list[int]) -> None:
        if any(item < 0 or item > 100 for item in weights):
            raise SceneMapError("INVALID_PARAM", "规则项权重必须在0到100之间")
        total = sum(weights)
        if total < 80 or total > 100:
            raise SceneMapError("INVALID_PARAM", "规则项权重合计必须在80到100之间")

    def _create_version(
        self,
        rule: StandardRule,
        *,
        version_no: int,
        items: list[NormalizedRuleItem],
        actor: ProjectActor,
    ) -> StandardRuleVersion:
        snapshot = [item.to_snapshot() for item in sorted(items, key=lambda row: row.sort_order)]
        version = StandardRuleVersion(
            rule_id=rule.id,
            version_no=version_no,
            version_label=make_version_label(version_no),
            rule_items_snapshot=snapshot,
            edited_by_id=actor.user_id,
            edited_by=actor.display_name,
        )
        self.repo.add_version(version)
        self.repo.add_items(
            [
                StandardRuleItem(
                    rule_version_id=version.id,
                    sort_order=item.sort_order,
                    source_field_name=item.source_field_name,
                    field_type=item.field_type,
                    field_label=item.field_label,
                    operator=item.operator,
                    compare_value=item.compare_value,
                    compare_value_end=item.compare_value_end,
                    weight=item.weight,
                    logic_relation=item.logic_relation,
                    remark=item.remark,
                )
                for item in snapshot_to_normalized_items(snapshot)
            ]
        )
        return version

    def _items_for_version(
        self, version: StandardRuleVersion | None
    ) -> list[StandardRuleItemSchema]:
        if version is None:
            return []
        return [self._to_item_schema(item) for item in self.repo.list_items(version.id)]

    def _to_item_schema(self, item: StandardRuleItem) -> StandardRuleItemSchema:
        return StandardRuleItemSchema(
            id=item.id,
            sort_order=item.sort_order,
            source_field_name=item.source_field_name,
            field_type=item.field_type,
            field_label=item.field_label,
            operator=item.operator,
            compare_value=item.compare_value,
            compare_value_end=item.compare_value_end,
            weight=item.weight,
            logic_relation=item.logic_relation,
            logic_relation_label=logic_relation_label(item.logic_relation),
            remark=item.remark,
        )

    def _to_version_summary(self, version: StandardRuleVersion) -> StandardRuleVersionSummary:
        items = [self._to_item_schema(item) for item in self.repo.list_items(version.id)]
        item_dicts = [item.model_dump() for item in items]
        return StandardRuleVersionSummary(
            id=version.id,
            version_no=version.version_no,
            version_label=version.version_label,
            item_count=len(items),
            weight_total=sum(item.weight for item in items),
            logic_expression=build_logic_expression(item_dicts),
            edited_by_id=version.edited_by_id,
            edited_by=version.edited_by,
            edited_at=version.edited_at,
            items=items,
        )

    def _to_list_item(self, record: StandardRuleFlatRecord) -> StandardRuleListItem:
        items = self._items_for_version(record.current_version)
        item_dicts = [item.model_dump() for item in items]
        return StandardRuleListItem(
            id=record.rule.id,
            rule_code=record.rule.rule_code,
            project_id=record.project.id,
            project_code=record.project.project_code,
            project_name=record.project.project_name,
            level_1_id=record.primary.id,
            level_1_name=record.primary.category_name,
            level_2_id=record.secondary.id,
            level_2_name=record.secondary.category_name,
            level_3_id=record.tertiary.id,
            level_3_name=record.tertiary.category_name,
            area=record.tertiary.area,
            rule_name=record.rule.rule_name,
            rule_type=record.rule.rule_type,
            rule_type_label=STANDARD_RULE_TYPE_LABELS.get(
                record.rule.rule_type, record.rule.rule_type
            ),
            status=record.rule.status,
            status_label=STANDARD_RULE_STATUS_LABELS.get(record.rule.status, record.rule.status),
            current_version_id=record.current_version.id if record.current_version else None,
            current_version_label=record.current_version.version_label
            if record.current_version
            else "",
            version_count=record.version_count,
            last_edited_by_id=record.current_version.edited_by_id
            if record.current_version
            else record.rule.updated_by_id,
            last_edited_by=(
                record.current_version.edited_by
                if record.current_version
                else record.rule.updated_by
            ),
            last_edited_at=(
                record.current_version.edited_at
                if record.current_version
                else record.rule.updated_at
            ),
            item_count=len(items),
            weight_total=sum(item.weight for item in items),
            logic_expression=build_logic_expression(item_dicts),
            reference_text=record.rule.reference_text,
            created_by_id=record.rule.created_by_id,
            created_by=record.rule.created_by,
            created_at=record.rule.created_at,
            updated_by_id=record.rule.updated_by_id,
            updated_by=record.rule.updated_by,
            updated_at=record.rule.updated_at,
            published_at=record.rule.published_at,
            offline_at=record.rule.offline_at,
        )

    def _to_operation_history(self, item: AuditOperationLog) -> StandardRuleOperationHistory:
        return StandardRuleOperationHistory(
            id=item.id,
            operation_code=item.operation_code,
            operation_name=item.operation_name,
            operation_type=item.operation_type,
            actor_id=item.actor_id,
            actor_name=item.actor_name,
            created_at=item.created_at,
        )

    def _to_category_path(self, item: RuleCategoryPathRecord) -> RuleCategoryPath:
        return RuleCategoryPath(
            project_id=item.project.id,
            level_1_id=item.primary.id,
            level_1_name=item.primary.category_name,
            level_2_id=item.secondary.id,
            level_2_name=item.secondary.category_name,
            level_3_id=item.tertiary.id,
            level_3_name=item.tertiary.category_name,
            area=item.tertiary.area,
        )

    def _require_project(self, project_id: int) -> Project:
        project = self.repo.get_project(project_id)
        if project is None:
            raise SceneMapError("NOT_FOUND", "项目不存在", status_code=404)
        return project

    def _require_enabled_project(self, project_id: int) -> Project:
        project = self._require_project(project_id)
        if project.status != ProjectStatus.ENABLED.value:
            raise SceneMapError("INVALID_STATE", "项目已停用，不允许维护标准规则")
        return project

    def _require_category_path(
        self, tertiary_category_id: int, *, project_id: int
    ) -> RuleCategoryPathRecord:
        path = self.repo.get_category_path(tertiary_category_id)
        if path is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        if path.project.id != project_id:
            raise SceneMapError("INVALID_PARAM", "三级分类不属于所选项目")
        return path

    def _require_category_official(self, path: RuleCategoryPathRecord) -> None:
        if path.tertiary.status != SceneCategoryStatus.OFFICIAL.value:
            raise SceneMapError("INVALID_STATE", "场景信息未上线，不允许新引用")

    def _require_rule_flat(self, rule_id: int) -> StandardRuleFlatRecord:
        record = self.repo.get_rule_flat(rule_id)
        if record is None:
            raise SceneMapError("NOT_FOUND", "标准规则不存在", status_code=404)
        return record

    def _set_rule_active(self, rule: StandardRule, *, actor: ProjectActor) -> None:
        rule.status = StandardRuleStatus.ACTIVE.value
        rule.published_by_id = actor.user_id
        rule.published_by = actor.display_name
        rule.published_at = self._now()

    def _now(self):
        from app.models.time import utc_now

        return utc_now()
