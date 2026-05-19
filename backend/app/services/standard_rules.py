from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from io import BytesIO
from uuid import uuid4

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import SceneMapError
from app.domains.enums import (
    STANDARD_RULE_STATUS_LABELS,
    STANDARD_RULE_TYPE_LABELS,
    ProjectStatus,
    StandardRuleStatus,
)
from app.domains.standard_rules import (
    build_logic_expression,
    logic_relation_label,
    make_version_label,
    normalize_field_kind,
    normalize_logic_relation,
    normalize_rule_type,
    operators_for_field_type,
    split_between_value,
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
    ImportWarningItem,
    RuleCategoryPath,
    RuleFieldCandidate,
    RuleProjectOption,
    StandardRuleCreate,
    StandardRuleDetail,
    StandardRuleImportRow,
    StandardRuleItem as StandardRuleItemSchema,
    StandardRuleItemPayload,
    StandardRuleList,
    StandardRuleListItem,
    StandardRuleOperationHistory,
    StandardRuleUpdate,
    StandardRuleVersionSummary,
)
from app.services.audit_logs import AuditLogService, AuditRequestContext
from app.services.projects import ProjectActor, ProjectService


_IMPORT_BATCHES: dict[str, list[StandardRuleImportRow]] = {}

_IMPORT_TEMPLATE_HEADERS = [
    "所属项目",
    "一级分类",
    "二级分类",
    "三级分类",
    "规则名称",
    "规则类型",
    "规则项序号",
    "规则项字段",
    "操作符",
    "比较值",
    "权重",
    "规则项连接关系",
    "备注",
]
_IMPORT_FIELD_BY_HEADER = {
    "所属项目": "project_reference",
    "一级分类": "level_1_name",
    "二级分类": "level_2_name",
    "三级分类": "level_3_name",
    "规则名称": "rule_name",
    "规则类型": "rule_type",
    "规则项序号": "item_order",
    "规则项字段": "source_field_name",
    "操作符": "operator",
    "比较值": "compare_value",
    "权重": "weight",
    "规则项连接关系": "logic_relation",
    "备注": "remark",
}
_IMPORT_HEADER_BY_FIELD = {field: header for header, field in _IMPORT_FIELD_BY_HEADER.items()}
_IMPORT_REQUIRED_HEADERS = [
    "所属项目",
    "一级分类",
    "二级分类",
    "三级分类",
    "规则名称",
    "规则类型",
    "规则项序号",
    "规则项字段",
    "操作符",
    "权重",
]
_IMPORT_TEMPLATE_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def clear_standard_rule_import_batches() -> None:
    _IMPORT_BATCHES.clear()


@dataclass(frozen=True)
class NormalizedRuleItem:
    sort_order: int
    source_field_name: str
    field_type: str
    field_label: str
    operator: str
    compare_value: str
    compare_value_end: str
    weight: int
    logic_relation: str
    remark: str

    def to_snapshot(self) -> dict:
        return {
            "sort_order": self.sort_order,
            "source_field_name": self.source_field_name,
            "field_type": self.field_type,
            "field_label": self.field_label,
            "operator": self.operator,
            "compare_value": self.compare_value,
            "compare_value_end": self.compare_value_end,
            "weight": self.weight,
            "logic_relation": self.logic_relation,
            "logic_relation_label": logic_relation_label(self.logic_relation),
            "remark": self.remark,
        }


@dataclass(frozen=True)
class ImportResolvedRow:
    row_number: int
    row: StandardRuleImportRow
    project: Project
    category_path: RuleCategoryPathRecord
    field: DataSourceField
    rule_type: str
    logic_relation: str
    compare_value: str
    compare_value_end: str


class StandardRuleService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = StandardRuleRepository(db)

    def list_projects(self) -> list[RuleProjectOption]:
        return [
            RuleProjectOption(
                id=item.id,
                name=item.project_name,
                project_code=item.project_code,
                owner_name=item.owner_name,
                status=item.status,
            )
            for item in ProjectService(self.db).list_project_options()
        ]

    def list_category_paths(self, project_id: int) -> list[RuleCategoryPath]:
        self._require_enabled_project(project_id)
        return [self._to_category_path(item) for item in self.repo.list_category_paths(project_id)]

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

    def list_rules(
        self,
        *,
        project_id: int | None,
        level_1_id: int | None,
        level_2_id: int | None,
        level_3_id: int | None,
        status: str | None,
        created_by: str | None,
        keyword: str | None,
        page: int,
        page_size: int,
    ) -> StandardRuleList:
        if status and status not in STANDARD_RULE_STATUS_LABELS:
            raise SceneMapError("INVALID_PARAM", "规则状态不在可选范围内")
        offset = max(page - 1, 0) * page_size
        rows, total = self.repo.list_rules(
            project_id=project_id,
            level_1_id=level_1_id,
            level_2_id=level_2_id,
            level_3_id=level_3_id,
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
        history = [self._to_operation_history(item) for item in self.repo.list_operation_history(rule_id)]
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
        category_path = self._require_category_path(payload.tertiary_category_id, project_id=project.id)
        rule_type = normalize_rule_type(payload.rule_type)
        if self.repo.find_rule_by_name(project_id=project.id, rule_name=payload.rule_name):
            raise SceneMapError("DUPLICATE", "同一项目下规则名称不能重复")
        items = self._normalize_rule_items(project.id, payload.items)
        rule = StandardRule(
            project_id=project.id,
            tertiary_category_id=category_path.tertiary.id,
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
            self._record_rule_audit(
                rule,
                project,
                operation_code="rule.create",
                operation_name="新建标准规则",
                operation_type="create",
                actor=actor,
                request_context=request_context,
            )
            if payload.publish:
                self._record_rule_audit(
                    rule,
                    project,
                    operation_code="rule.publish",
                    operation_name="发布标准规则",
                    operation_type="publish",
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
        category_path = self._require_category_path(payload.tertiary_category_id, project_id=project.id)
        duplicate = self.repo.find_rule_by_name(project_id=project.id, rule_name=payload.rule_name)
        if duplicate is not None and duplicate.id != rule_id:
            raise SceneMapError("DUPLICATE", "同一项目下规则名称不能重复")
        items = self._normalize_rule_items(project.id, payload.items)
        try:
            rule.tertiary_category_id = category_path.tertiary.id
            rule.rule_name = payload.rule_name.strip()
            rule.rule_type = normalize_rule_type(payload.rule_type)
            rule.reference_text = payload.reference_text.strip()
            rule.updated_by_id = actor.user_id
            rule.updated_by = actor.display_name
            version = self._create_version(
                rule,
                version_no=self.repo.next_version_no(rule.id),
                items=items,
                actor=actor,
            )
            rule.current_version_id = version.id
            self._record_rule_audit(
                rule,
                project,
                operation_code="rule.update",
                operation_name="编辑标准规则",
                operation_type="update",
                actor=actor,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "标准规则名称或规则项排序重复") from exc
        return self.get_rule_detail(rule.id)

    def publish_rule(
        self,
        rule_id: int,
        *,
        actor: ProjectActor,
        request_context: AuditRequestContext | None = None,
    ) -> dict[str, str]:
        record = self._require_rule_flat(rule_id)
        rule = record.rule
        if rule.status not in (StandardRuleStatus.UNPUBLISHED.value, StandardRuleStatus.OFFLINE.value):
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
        self._record_rule_audit(
            rule,
            project,
            operation_code="rule.publish",
            operation_name="发布标准规则",
            operation_type="publish",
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
        self._record_rule_audit(
            rule,
            project,
            operation_code="rule.offline",
            operation_name="下线标准规则",
            operation_type="offline",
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
            self._record_rule_audit(
                rule,
                project,
                operation_code="rule.delete",
                operation_name="删除未发布标准规则",
                operation_type="delete",
                actor=actor,
                request_context=request_context,
            )
            self.repo.delete_rule(rule)
            self.db.commit()
            return {"deleted": True, "delete_mode": "hard"}
        rule.is_deleted = True
        rule.updated_by_id = actor.user_id
        rule.updated_by = actor.display_name
        self._record_rule_audit(
            rule,
            project,
            operation_code="rule.delete",
            operation_name="删除已下线标准规则",
            operation_type="delete",
            actor=actor,
            request_context=request_context,
        )
        self.db.commit()
        return {"deleted": True, "delete_mode": "soft"}

    @staticmethod
    def build_import_template() -> bytes:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "标准规则导入"
        sheet.append(_IMPORT_TEMPLATE_HEADERS)
        sheet.append(
            [
                "项目编码/项目名称/项目ID",
                "交易服务",
                "订单咨询",
                "物流进度查询",
                "物流进度识别规则",
                "确定性",
                1,
                "print_content",
                "包含",
                "物流",
                100,
                "",
                "示例行，导入前请删除或替换",
            ]
        )
        widths = [24, 16, 16, 18, 24, 14, 12, 18, 12, 24, 10, 16, 30]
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
        for item in [
            ("所属项目", "必填；支持填写项目ID、项目编码或项目名称。"),
            ("一级/二级/三级分类", "必填；必须匹配所属项目下唯一三级分类路径。"),
            ("规则名称", "同一项目下不可重复；多行同名规则会合并为一条规则。"),
            ("规则类型", "必填；可填：确定性、非确定性。"),
            ("规则项序号", "同一规则内从1开始且必须连续，不能重复。"),
            ("操作符", "文本：包含/不包含/为空/等于/不等于；数字：介于/不介于/大于/大于等于/小于/小于等于；日期时间：介于。"),
            ("比较值", "介于类操作符可用“开始~结束”填写。"),
            ("权重", "单项0到100；同一规则权重合计必须在80到100。"),
            ("规则项连接关系", "除最后一条规则项外必填：且/或；最后一条留空。"),
        ]:
            note.append(list(item))
        note.column_dimensions["A"].width = 20
        note.column_dimensions["B"].width = 92
        for cell in note[1]:
            cell.font = Font(bold=True)

        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def validate_import_file(self, *, content: bytes, filename: str) -> dict:
        rows, parse_errors = self._parse_import_file(content=content, filename=filename)
        if parse_errors:
            return self._import_result(valid=False, rows=rows, errors=parse_errors, warnings=[])
        return self.validate_import(rows)

    def validate_import(self, rows: list[StandardRuleImportRow]) -> dict:
        errors, warnings, _resolved = self._validate_import_rows(rows)
        if errors:
            return self._import_result(valid=False, rows=rows, errors=errors, warnings=warnings)
        import_batch_id = str(uuid4())
        _IMPORT_BATCHES[import_batch_id] = rows
        result = self._import_result(valid=True, rows=rows, errors=[], warnings=warnings)
        result["import_batch_id"] = import_batch_id
        return result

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
        errors, _warnings, resolved_rows = self._validate_import_rows(rows)
        if errors:
            raise SceneMapError(
                "IMPORT_VALIDATION_ERROR",
                "导入校验失败",
                data={"errors": [item.model_dump() for item in errors]},
            )
        grouped = self._group_resolved_import_rows(resolved_rows)
        created_rules = 0
        created_items = 0
        try:
            for group_rows in grouped.values():
                first = group_rows[0]
                payload_items = [
                    StandardRuleItemPayload(
                        source_field_name=item.field.source_field_name,
                        field_type=item.field.field_type,
                        field_label=item.field.default_label,
                        operator=item.row.operator.strip(),
                        compare_value=item.compare_value,
                        compare_value_end=item.compare_value_end,
                        weight=item.row.weight,
                        logic_relation=item.logic_relation,
                        remark=item.row.remark,
                        sort_order=item.row.item_order,
                    )
                    for item in sorted(group_rows, key=lambda row: row.row.item_order)
                ]
                rule = StandardRule(
                    project_id=first.project.id,
                    tertiary_category_id=first.category_path.tertiary.id,
                    rule_name=first.row.rule_name.strip(),
                    rule_type=first.rule_type,
                    status=StandardRuleStatus.UNPUBLISHED.value,
                    reference_text="",
                    is_deleted=False,
                    created_by_id=actor.user_id,
                    created_by=actor.display_name,
                    updated_by_id=actor.user_id,
                    updated_by=actor.display_name,
                )
                self.repo.add_rule(rule)
                normalized_items = self._normalize_rule_items(first.project.id, payload_items)
                version = self._create_version(rule, version_no=1, items=normalized_items, actor=actor)
                rule.current_version_id = version.id
                self._record_rule_audit(
                    rule,
                    first.project,
                    operation_code="rule.import.create",
                    operation_name="导入标准规则",
                    operation_type="import",
                    actor=actor,
                    request_context=request_context,
                )
                created_rules += 1
                created_items += len(normalized_items)
            AuditLogService(self.db).record_operation(
                module_code="standard.rule",
                module_name="标准规则库",
                operation_code="rule.import",
                operation_name="批量导入标准规则",
                operation_type="import",
                target_type="standard_rule_import",
                target_id=import_batch_id,
                target_code=import_batch_id,
                target_name=f"标准规则导入 {created_rules} 条规则/{created_items} 条规则项",
                actor_id=actor.user_id,
                actor_name=actor.display_name,
                actor_role_codes=actor.role_codes,
                request_context=request_context,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise SceneMapError("DUPLICATE", "导入数据包含重复标准规则") from exc
        del _IMPORT_BATCHES[import_batch_id]
        return {
            "created_rules": created_rules,
            "created_items": created_items,
            "import_batch_id": import_batch_id,
        }

    def _validate_import_rows(
        self,
        rows: list[StandardRuleImportRow],
    ) -> tuple[list[ImportErrorItem], list[ImportWarningItem], list[ImportResolvedRow]]:
        errors: list[ImportErrorItem] = []
        warnings: list[ImportWarningItem] = []
        resolved: list[ImportResolvedRow] = []
        field_cache: dict[int, dict[str, DataSourceField]] = {}
        subjects: dict[tuple[int, str], tuple[str, str, str, str]] = {}
        item_orders: dict[tuple[int, str], list[int]] = defaultdict(list)
        group_rows: dict[tuple[int, str], list[int]] = defaultdict(list)
        row_error_numbers: set[int] = set()
        row_by_number: dict[int, StandardRuleImportRow] = {}

        for index, row in enumerate(rows, start=1):
            row_number = row.source_row_number or index
            row_by_number[row_number] = row
            project = self._resolve_import_project(row)
            if project is None:
                self._append_import_error(errors, row_error_numbers, row_number, row, "project_reference", "项目不存在")
                continue
            if project.status != ProjectStatus.ENABLED.value:
                self._append_import_error(errors, row_error_numbers, row_number, row, "project_reference", "项目已停用")
            category_path = self.repo.find_category_path_by_names(
                project_id=project.id,
                level_1_name=row.level_1_name,
                level_2_name=row.level_2_name,
                level_3_name=row.level_3_name,
            )
            if category_path is None:
                self._append_import_error(errors, row_error_numbers, row_number, row, "level_3_name", "场景分类路径不存在")
                continue
            try:
                rule_type = normalize_rule_type(row.rule_type)
            except SceneMapError as exc:
                self._append_import_error(errors, row_error_numbers, row_number, row, "rule_type", exc.message)
                rule_type = ""
            if not row.rule_name.strip():
                self._append_import_error(errors, row_error_numbers, row_number, row, "rule_name", "规则名称不能为空")
            if project.id not in field_cache:
                field_cache[project.id] = {
                    item.source_field_name: item
                    for item in ProjectService(self.db).list_project_source_fields(project.id)
                }
            field = field_cache[project.id].get(row.source_field_name.strip())
            if field is None:
                self._append_import_error(errors, row_error_numbers, row_number, row, "source_field_name", "规则项字段不存在")
                continue
            compare_value = row.compare_value.strip()
            compare_value_end = ""
            try:
                if row.operator.strip() in {"介于", "不介于"}:
                    compare_value, compare_value_end = split_between_value(compare_value)
                compare_value, compare_value_end = validate_compare_value(
                    field_type=field.field_type,
                    operator=row.operator.strip(),
                    compare_value=compare_value,
                    compare_value_end=compare_value_end,
                )
            except SceneMapError as exc:
                self._append_import_error(errors, row_error_numbers, row_number, row, "compare_value", exc.message)
            try:
                logic_relation = normalize_logic_relation(row.logic_relation)
            except SceneMapError as exc:
                self._append_import_error(errors, row_error_numbers, row_number, row, "logic_relation", exc.message)
                logic_relation = ""
            if self.repo.find_rule_by_name(project_id=project.id, rule_name=row.rule_name):
                self._append_import_error(errors, row_error_numbers, row_number, row, "rule_name", "同一项目下规则名称已存在")

            group_key = (project.id, row.rule_name.strip().casefold())
            subject = (
                category_path.primary.category_name,
                category_path.secondary.category_name,
                category_path.tertiary.category_name,
                rule_type,
            )
            if group_key in subjects and subjects[group_key] != subject:
                self._append_import_error(errors, row_error_numbers, row_number, row, "rule_name", "同名规则主体字段不一致")
            else:
                subjects[group_key] = subject
            item_orders[group_key].append(row.item_order)
            group_rows[group_key].append(row_number)
            resolved.append(
                ImportResolvedRow(
                    row_number=row_number,
                    row=row,
                    project=project,
                    category_path=category_path,
                    field=field,
                    rule_type=rule_type,
                    logic_relation=logic_relation,
                    compare_value=compare_value,
                    compare_value_end=compare_value_end,
                )
            )

        grouped_resolved = self._group_resolved_import_rows(resolved)
        for group_key, orders in item_orders.items():
            duplicate_orders = [order for order, count in Counter(orders).items() if count > 1]
            if duplicate_orders:
                for row_number in group_rows[group_key]:
                    row = row_by_number[row_number]
                    self._append_import_error(errors, row_error_numbers, row_number, row, "item_order", "同一规则下规则项序号重复")
                continue
            expected = list(range(1, len(orders) + 1))
            if sorted(orders) != expected:
                for row_number in group_rows[group_key]:
                    row = row_by_number[row_number]
                    self._append_import_error(errors, row_error_numbers, row_number, row, "item_order", "同一规则下规则项序号必须从1开始连续")

        for group_rows_resolved in grouped_resolved.values():
            sorted_rows = sorted(group_rows_resolved, key=lambda item: item.row.item_order)
            weights = [item.row.weight for item in sorted_rows]
            try:
                self._ensure_weight_total(weights)
            except SceneMapError as exc:
                for item in sorted_rows:
                    row_number = item.row_number
                    self._append_import_error(errors, row_error_numbers, row_number, item.row, "weight", exc.message)
            for index, item in enumerate(sorted_rows):
                row_number = item.row_number
                if index < len(sorted_rows) - 1 and not item.logic_relation:
                    self._append_import_error(errors, row_error_numbers, row_number, item.row, "logic_relation", "非最后一条规则项必须填写连接关系")
                if index == len(sorted_rows) - 1 and item.logic_relation:
                    warnings.append(
                        ImportWarningItem(
                            row_number=row_number,
                            field=self._import_field_label(item.row, "logic_relation"),
                            message="最后一条规则项连接关系会被系统忽略",
                        )
                    )
                    item.row.logic_relation = ""

        return errors, warnings, resolved

    def _group_resolved_import_rows(
        self,
        rows: list[ImportResolvedRow],
    ) -> dict[tuple[int, str], list[ImportResolvedRow]]:
        grouped: dict[tuple[int, str], list[ImportResolvedRow]] = defaultdict(list)
        for item in rows:
            grouped[(item.project.id, item.row.rule_name.strip().casefold())].append(item)
        return grouped

    def _parse_import_file(
        self,
        *,
        content: bytes,
        filename: str,
    ) -> tuple[list[StandardRuleImportRow], list[ImportErrorItem]]:
        clean_filename = filename.strip().lower()
        if clean_filename and not clean_filename.endswith(".xlsx"):
            return [], [ImportErrorItem(row_number=0, field="模板", message="请上传 .xlsx 格式的标准规则导入模板")]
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
        rows: list[StandardRuleImportRow] = []
        errors: list[ImportErrorItem] = []
        for frame_index, record in frame.iterrows():
            excel_row_number = int(frame_index) + 2
            values = {header: str(record.get(header, "")).strip() for header in _IMPORT_TEMPLATE_HEADERS}
            if not any(values.values()):
                continue
            for header in _IMPORT_REQUIRED_HEADERS:
                if not values[header]:
                    errors.append(ImportErrorItem(row_number=excel_row_number, field=header, message="字段不能为空"))
            project = self.repo.find_project_by_reference(values["所属项目"])
            row_errors: list[str] = []
            try:
                item_order = int(values["规则项序号"] or 0)
            except ValueError:
                item_order = 0
                row_errors.append("规则项序号必须是整数")
            try:
                weight = int(float(values["权重"] or "0"))
            except ValueError:
                weight = -1
                row_errors.append("权重必须是数字")
            for message in row_errors:
                field = "规则项序号" if "序号" in message else "权重"
                errors.append(ImportErrorItem(row_number=excel_row_number, field=field, message=message))
            rows.append(
                StandardRuleImportRow(
                    project_id=project.id if project is not None else 0,
                    project_reference=values["所属项目"],
                    level_1_name=values["一级分类"],
                    level_2_name=values["二级分类"],
                    level_3_name=values["三级分类"],
                    rule_name=values["规则名称"],
                    rule_type=values["规则类型"],
                    item_order=max(item_order, 1),
                    source_field_name=values["规则项字段"],
                    operator=values["操作符"],
                    compare_value=values["比较值"],
                    weight=max(weight, 0),
                    logic_relation=values["规则项连接关系"],
                    remark=values["备注"],
                    source_row_number=excel_row_number,
                    source_field_labels=dict(_IMPORT_HEADER_BY_FIELD),
                )
            )
        if not rows:
            errors.append(ImportErrorItem(row_number=0, field="模板", message="导入文件没有可导入的数据行"))
        return rows, errors

    def _import_result(
        self,
        *,
        valid: bool,
        rows: list[StandardRuleImportRow],
        errors: list[ImportErrorItem],
        warnings: list[ImportWarningItem],
    ) -> dict:
        invalid_row_numbers = {item.row_number for item in errors if item.row_number > 0}
        return {
            "valid": valid,
            "import_batch_id": None,
            "errors": [item.model_dump() for item in errors],
            "warnings": [item.model_dump() for item in warnings],
            "rows": [item.model_dump() for item in rows],
            "summary": {"total": len(rows), "valid": len(rows) - len(invalid_row_numbers)},
        }

    def _append_import_error(
        self,
        errors: list[ImportErrorItem],
        row_error_numbers: set[int],
        row_number: int,
        row: StandardRuleImportRow,
        field: str,
        message: str,
    ) -> None:
        row_error_numbers.add(row_number)
        errors.append(
            ImportErrorItem(
                row_number=row_number,
                field=self._import_field_label(row, field),
                message=message,
            )
        )

    def _import_field_label(self, row: StandardRuleImportRow, field: str) -> str:
        return row.source_field_labels.get(field, _IMPORT_HEADER_BY_FIELD.get(field, field))

    def _resolve_import_project(self, row: StandardRuleImportRow) -> Project | None:
        if row.project_id:
            return self.repo.get_project(row.project_id)
        return self.repo.find_project_by_reference(row.project_reference)

    def _normalize_rule_items(
        self,
        project_id: int,
        payload_items: list[StandardRuleItemPayload],
    ) -> list[NormalizedRuleItem]:
        source_fields = {
            item.source_field_name: item
            for item in ProjectService(self.db).list_project_source_fields(project_id)
        }
        normalized: list[NormalizedRuleItem] = []
        orders = [item.sort_order for item in payload_items]
        if sorted(orders) != list(range(1, len(orders) + 1)):
            raise SceneMapError("INVALID_PARAM", "规则项排序必须从1开始连续")
        for index, item in enumerate(sorted(payload_items, key=lambda row: row.sort_order)):
            field = source_fields.get(item.source_field_name.strip())
            if field is None:
                raise SceneMapError("INVALID_PARAM", "规则项字段不属于当前项目依赖数据源")
            compare_value, compare_value_end = validate_compare_value(
                field_type=field.field_type,
                operator=item.operator.strip(),
                compare_value=item.compare_value,
                compare_value_end=item.compare_value_end,
            )
            logic_relation = normalize_logic_relation(item.logic_relation)
            if index < len(payload_items) - 1 and not logic_relation:
                raise SceneMapError("INVALID_PARAM", "非最后一条规则项必须配置且/或连接关系")
            if index == len(payload_items) - 1:
                logic_relation = ""
            normalized.append(
                NormalizedRuleItem(
                    sort_order=item.sort_order,
                    source_field_name=field.source_field_name,
                    field_type=field.field_type,
                    field_label=(item.field_label or field.default_label or field.source_field_name).strip(),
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

    def _items_for_version(self, version: StandardRuleVersion | None) -> list[StandardRuleItemSchema]:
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
            project_id=record.project.id,
            project_code=record.project.project_code,
            project_name=record.project.project_name,
            level_1_id=record.primary.id,
            level_1_name=record.primary.category_name,
            level_2_id=record.secondary.id,
            level_2_name=record.secondary.category_name,
            level_3_id=record.tertiary.id,
            level_3_name=record.tertiary.category_name,
            rule_name=record.rule.rule_name,
            rule_type=record.rule.rule_type,
            rule_type_label=STANDARD_RULE_TYPE_LABELS.get(record.rule.rule_type, record.rule.rule_type),
            status=record.rule.status,
            status_label=STANDARD_RULE_STATUS_LABELS.get(record.rule.status, record.rule.status),
            current_version_id=record.current_version.id if record.current_version else None,
            current_version_label=record.current_version.version_label if record.current_version else "",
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

    def _require_category_path(self, tertiary_category_id: int, *, project_id: int) -> RuleCategoryPathRecord:
        path = self.repo.get_category_path(tertiary_category_id)
        if path is None:
            raise SceneMapError("NOT_FOUND", "三级分类不存在", status_code=404)
        if path.project.id != project_id:
            raise SceneMapError("INVALID_PARAM", "三级分类不属于所选项目")
        return path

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

    def _record_rule_audit(
        self,
        rule: StandardRule,
        project: Project,
        *,
        operation_code: str,
        operation_name: str,
        operation_type: str,
        actor: ProjectActor,
        request_context: AuditRequestContext | None,
    ) -> None:
        AuditLogService(self.db).record_operation(
            module_code="standard.rule",
            module_name="标准规则库",
            operation_code=operation_code,
            operation_name=operation_name,
            operation_type=operation_type,
            target_type="standard_rule",
            target_id=str(rule.id),
            target_code=str(rule.id),
            target_name=rule.rule_name,
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
            actor_role_codes=actor.role_codes,
            request_context=request_context,
        )

    def _now(self):
        from app.models.time import utc_now

        return utc_now()


def snapshot_to_normalized_items(snapshot: list[dict]) -> list[NormalizedRuleItem]:
    return [
        NormalizedRuleItem(
            sort_order=int(item["sort_order"]),
            source_field_name=str(item["source_field_name"]),
            field_type=str(item["field_type"]),
            field_label=str(item["field_label"]),
            operator=str(item["operator"]),
            compare_value=str(item["compare_value"]),
            compare_value_end=str(item["compare_value_end"]),
            weight=int(item["weight"]),
            logic_relation=str(item["logic_relation"]),
            remark=str(item["remark"]),
        )
        for item in snapshot
    ]
