from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.exc import IntegrityError

from app.core.exceptions import SceneMapError
from app.domains.enums import ProjectStatus, StandardRuleStatus
from app.domains.standard_rules import (
    normalize_logic_relation,
    normalize_rule_type,
    split_between_value,
    validate_compare_value,
)
from app.models.projects import Project
from app.models.rules import StandardRule
from app.repositories.standard_rules import RuleCategoryPathRecord
from app.schemas.projects import DataSourceField
from app.schemas.standard_rules import ImportErrorItem, ImportWarningItem, StandardRuleImportRow, StandardRuleItemPayload
from app.services.platform.audit_logs import AuditLogService, AuditRequestContext
from app.services.imports import (
    ImportBatchStore,
    build_excel_import_template,
    build_import_result,
    read_excel_import_frame,
)
from app.services.project import ProjectActor, ProjectService
from app.services.standard_rule.audit import record_rule_audit, rule_operation
from app.services.standard_rule.import_columns import (
    IMPORT_ADDITIONAL_NOTES,
    IMPORT_ALL_ROW_REQUIRED_HEADERS,
    IMPORT_COLUMNS,
    IMPORT_HEADER_BY_FIELD,
    IMPORT_RULE_REQUIRED_HEADERS,
    IMPORT_TEMPLATE_HEADERS,
)

if TYPE_CHECKING:
    from app.services.standard_rule.service import StandardRuleService


_IMPORT_BATCH_STORE = ImportBatchStore[StandardRuleImportRow]()


def clear_standard_rule_import_batches() -> None:
    _IMPORT_BATCH_STORE.clear()


@dataclass(frozen=True)
class ImportResolvedRow:
    group_id: int
    row_number: int
    row: StandardRuleImportRow
    project: Project
    category_path: RuleCategoryPathRecord
    field: DataSourceField
    rule_name: str
    rule_type: str
    reference_text: str
    logic_relation: str
    compare_value: str
    compare_value_end: str


class StandardRuleImportService:
    def __init__(self, owner: StandardRuleService) -> None:
        self.owner = owner
        self.db = owner.db
        self.repo = owner.repo

    @staticmethod
    def build_import_template() -> bytes:
        return build_excel_import_template(
            sheet_title="标准规则导入",
            columns=IMPORT_COLUMNS,
            additional_notes=IMPORT_ADDITIONAL_NOTES,
            note_first_col_width=26,
            note_second_col_width=92,
        )

    def validate_import_file(self, *, content: bytes, filename: str, project_id: int) -> dict:
        rows, parse_errors, raw_row_count = self._parse_import_file(content=content, filename=filename)
        if parse_errors and not rows:
            return self._import_result(
                valid=False,
                rows=rows,
                errors=parse_errors,
                warnings=[],
                total_rows=raw_row_count,
            )
        rows = [row.model_copy(update={"project_id": project_id}) for row in rows]
        errors, warnings, _resolved = self._validate_import_rows(rows)
        errors = [*parse_errors, *errors]
        if errors:
            return self._import_result(
                valid=False,
                rows=rows,
                errors=errors,
                warnings=warnings,
                total_rows=raw_row_count,
            )
        import_batch_id = _IMPORT_BATCH_STORE.create(rows)
        result = self._import_result(
            valid=True,
            rows=rows,
            errors=[],
            warnings=warnings,
            total_rows=raw_row_count,
        )
        result["import_batch_id"] = import_batch_id
        return result

    def validate_import(self, rows: list[StandardRuleImportRow], *, project_id: int) -> dict:
        rows = [row.model_copy(update={"project_id": project_id}) for row in rows]
        errors, warnings, _resolved = self._validate_import_rows(rows)
        if errors:
            return self._import_result(valid=False, rows=rows, errors=errors, warnings=warnings)
        import_batch_id = _IMPORT_BATCH_STORE.create(rows)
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
        rows = _IMPORT_BATCH_STORE.get(import_batch_id)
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
                        remark="",
                        sort_order=item.row.item_order,
                    )
                    for item in sorted(group_rows, key=lambda row: row.row.item_order)
                ]
                rule = StandardRule(
                    project_id=first.project.id,
                    tertiary_category_id=first.category_path.tertiary.id,
                    rule_code=self.owner.code_service.next_standard_rule_code(first.project.project_code),
                    rule_name=first.rule_name,
                    rule_type=first.rule_type,
                    status=StandardRuleStatus.UNPUBLISHED.value,
                    reference_text=first.reference_text,
                    is_deleted=False,
                    created_by_id=actor.user_id,
                    created_by=actor.display_name,
                    updated_by_id=actor.user_id,
                    updated_by=actor.display_name,
                )
                self.repo.add_rule(rule)
                normalized_items = self.owner._normalize_rule_items(first.project.id, payload_items)
                version = self.owner._create_version(rule, version_no=1, items=normalized_items, actor=actor)
                rule.current_version_id = version.id
                record_rule_audit(
                    self.db,
                    rule,
                    first.project,
                    operation=rule_operation(
                        operation_code="rule.import.create",
                        operation_name="导入标准规则",
                        operation_type="import",
                    ),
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
        _IMPORT_BATCH_STORE.discard(import_batch_id)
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
        item_orders: dict[int, list[int]] = defaultdict(list)
        group_rows: dict[int, list[int]] = defaultdict(list)
        row_error_numbers: set[int] = set()
        row_by_number: dict[int, StandardRuleImportRow] = {}
        raw_groups: dict[str, list[tuple[int, StandardRuleImportRow]]] = {}

        for index, row in enumerate(rows, start=1):
            row_number = row.source_row_number or index
            row_by_number[row_number] = row
            rule_name = row.rule_name.strip()
            if not rule_name:
                self._append_import_error(
                    errors,
                    row_error_numbers,
                    row_number,
                    row,
                    "rule_name",
                    "所属标准规则名称不能为空",
                )
                rule_name = f"__empty_rule_name_row_{row_number}"
            raw_groups.setdefault(rule_name.casefold(), []).append((row_number, row))

        for group_id, raw_group_rows in enumerate(raw_groups.values(), start=1):
            anchor_candidates = [
                (row_number, row)
                for row_number, row in raw_group_rows
                if row.item_order == 1
            ]
            if not anchor_candidates:
                for row_number, row in raw_group_rows:
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "item_order",
                        "同一所属标准规则名称分组内规则项序号必须从1开始连续",
                    )
                anchor_row_number, anchor = raw_group_rows[0]
            else:
                anchor_row_number, anchor = anchor_candidates[0]
            project = self._resolve_import_project(anchor)
            if project is None:
                self._append_import_error(
                    errors,
                    row_error_numbers,
                    anchor_row_number,
                    anchor,
                    "project_id",
                    "项目不存在",
                )
            elif project.status != ProjectStatus.ENABLED.value:
                self._append_import_error(
                    errors,
                    row_error_numbers,
                    anchor_row_number,
                    anchor,
                    "project_id",
                    "项目已停用",
                )
            category_path: RuleCategoryPathRecord | None = None
            if project is not None:
                category_path = self.repo.find_category_path_by_names(
                    project_id=project.id,
                    level_1_name=anchor.level_1_name,
                    level_2_name=anchor.level_2_name,
                    level_3_name=anchor.level_3_name,
                )
                if category_path is None:
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        anchor_row_number,
                        anchor,
                        "level_3_name",
                        "场景分类路径不存在",
                    )
            try:
                rule_type = normalize_rule_type(anchor.rule_type)
            except SceneMapError as exc:
                self._append_import_error(
                    errors,
                    row_error_numbers,
                    anchor_row_number,
                    anchor,
                    "rule_type",
                    exc.message,
                )
                rule_type = ""
            rule_name = anchor.rule_name.strip()
            if (
                project is not None
                and rule_name
                and self.repo.find_rule_by_name(project_id=project.id, rule_name=rule_name)
            ):
                self._append_import_error(
                    errors,
                    row_error_numbers,
                    anchor_row_number,
                    anchor,
                    "rule_name",
                    "同一项目下所属标准规则名称已存在",
                )
            if project is not None and project.id not in field_cache:
                field_cache[project.id] = {
                    item.source_field_name: item
                    for item in ProjectService(self.db).list_project_source_fields(project.id)
                }

            for row_number, row in raw_group_rows:
                item_orders[group_id].append(row.item_order)
                group_rows[group_id].append(row_number)
                try:
                    logic_relation = normalize_logic_relation(row.logic_relation)
                except SceneMapError as exc:
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "logic_relation",
                        exc.message,
                    )
                    logic_relation = ""
                if project is None:
                    continue
                field = field_cache[project.id].get(row.source_field_name.strip())
                if field is None:
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "source_field_name",
                        "规则项字段不存在",
                    )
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
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "compare_value",
                        exc.message,
                    )
                if category_path is None:
                    continue
                resolved.append(
                    ImportResolvedRow(
                        group_id=group_id,
                        row_number=row_number,
                        row=row,
                        project=project,
                        category_path=category_path,
                        field=field,
                        rule_name=rule_name,
                        rule_type=rule_type,
                        reference_text=anchor.reference_text.strip(),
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
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "item_order",
                        "同一规则下规则项序号重复",
                    )
                continue
            expected = list(range(1, len(orders) + 1))
            if sorted(orders) != expected:
                for row_number in group_rows[group_key]:
                    row = row_by_number[row_number]
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        row,
                        "item_order",
                        "同一规则下规则项序号必须从1开始连续",
                    )

        for group_rows_resolved in grouped_resolved.values():
            sorted_rows = sorted(group_rows_resolved, key=lambda item: item.row.item_order)
            weights = [item.row.weight for item in sorted_rows]
            try:
                self.owner._ensure_weight_total(weights)
            except SceneMapError as exc:
                for item in sorted_rows:
                    row_number = item.row_number
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        item.row,
                        "weight",
                        exc.message,
                    )
            for index, item in enumerate(sorted_rows):
                row_number = item.row_number
                if index < len(sorted_rows) - 1 and not item.logic_relation:
                    self._append_import_error(
                        errors,
                        row_error_numbers,
                        row_number,
                        item.row,
                        "logic_relation",
                        "非最后一条规则项必须填写连接关系",
                    )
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

    def _group_resolved_import_rows(self, rows: list[ImportResolvedRow]) -> dict[int, list[ImportResolvedRow]]:
        grouped: dict[int, list[ImportResolvedRow]] = defaultdict(list)
        for item in rows:
            grouped[item.group_id].append(item)
        return grouped

    def _parse_import_file(
        self,
        *,
        content: bytes,
        filename: str,
    ) -> tuple[list[StandardRuleImportRow], list[ImportErrorItem], int]:
        parsed = read_excel_import_frame(
            content=content,
            filename=filename,
            template_headers=IMPORT_TEMPLATE_HEADERS,
            template_label="标准规则",
            error_factory=lambda row_number, field, message: ImportErrorItem(
                row_number=row_number,
                field=field,
                message=message,
            ),
        )
        if parsed.errors or parsed.frame is None:
            return [], parsed.errors, parsed.raw_row_count
        frame = parsed.frame
        rows: list[StandardRuleImportRow] = []
        errors: list[ImportErrorItem] = []
        for frame_index, record in frame.iterrows():
            excel_row_number = int(frame_index) + 2
            values = {header: str(record.get(header, "")).strip() for header in IMPORT_TEMPLATE_HEADERS}
            if not any(values.values()):
                continue
            row_errors: list[str] = []
            try:
                item_order = int(values["规则项序号"] or 0)
            except ValueError:
                item_order = 0
                row_errors.append("规则项序号必须是整数")
            weight_text = values["权重"]
            if not weight_text:
                weight = -1
            else:
                try:
                    weight = int(float(weight_text))
                except ValueError:
                    weight = -1
                    row_errors.append("权重必须是数字")
            for message in row_errors:
                field = "规则项序号" if "序号" in message else "权重"
                errors.append(ImportErrorItem(row_number=excel_row_number, field=field, message=message))
            required_headers = list(IMPORT_ALL_ROW_REQUIRED_HEADERS)
            if item_order == 1:
                required_headers.extend(IMPORT_RULE_REQUIRED_HEADERS)
            for header in required_headers:
                if not values[header]:
                    errors.append(ImportErrorItem(row_number=excel_row_number, field=header, message="字段不能为空"))
            rows.append(
                StandardRuleImportRow(
                    project_id=0,
                    level_1_name=values["所属规则一级分类"],
                    level_2_name=values["所属规则二级分类"],
                    level_3_name=values["所属规则三级分类"],
                    rule_name=values["所属标准规则名称"],
                    rule_type=values["所属规则类型"],
                    item_order=max(item_order, 1),
                    source_field_name=values["规则项字段"],
                    operator=values["操作符"],
                    compare_value=values["比较值"],
                    weight=max(weight, 0),
                    logic_relation=values["规则项连接关系"],
                    reference_text=values["所属规则备注"],
                    source_row_number=excel_row_number,
                    source_field_labels=dict(IMPORT_HEADER_BY_FIELD),
                )
            )
        if not rows:
            errors.append(ImportErrorItem(row_number=0, field="模板", message="导入文件没有可导入的数据行"))
        return rows, errors, parsed.raw_row_count

    def _import_result(
        self,
        *,
        valid: bool,
        rows: list[StandardRuleImportRow],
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
            include_rows=True,
        )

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
        return row.source_field_labels.get(field, IMPORT_HEADER_BY_FIELD.get(field, field))

    def _resolve_import_project(self, row: StandardRuleImportRow) -> Project | None:
        if not row.project_id:
            return None
        return self.repo.get_project(row.project_id)
