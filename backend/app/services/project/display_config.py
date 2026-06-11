from __future__ import annotations

from app.core.exceptions import SceneMapError
from app.domains.project_display import (
    DATA_DISPLAY_MODULES,
    default_display_modules,
    infer_positive_result_codes,
)
from app.domains.projects import clean_field_display_name
from app.domains.standard_rules import (
    normalize_field_kind,
    normalize_logic_relation,
    validate_compare_value,
)
from app.models.projects import (
    AnnotationResultOption as AnnotationResultOptionModel,
    ProjectCoverageCondition as ProjectCoverageConditionModel,
    ProjectDataDisplayConfig as ProjectDataDisplayConfigModel,
    ProjectDisplayField as ProjectDisplayFieldModel,
)
from app.schemas.annotation import AnnotationConditionPayload
from app.schemas.projects import (
    ProjectCoverageCondition,
    ProjectDataDisplayConfig,
    ProjectDataDisplayConfigPayload,
)


class ProjectDataDisplayConfigService:
    def normalize_payload(
        self,
        payload: ProjectDataDisplayConfigPayload,
        *,
        display_fields: list[ProjectDisplayFieldModel],
        result_options: list[AnnotationResultOptionModel],
    ) -> ProjectDataDisplayConfigPayload:
        display_modules = self._normalize_display_modules(payload.display_modules)
        positive_result_codes = self._normalize_positive_result_codes(
            payload.positive_result_codes,
            result_options,
        )
        coverage_conditions = self._normalize_coverage_conditions(
            payload.coverage_conditions,
            display_fields,
        )
        return ProjectDataDisplayConfigPayload(
            display_modules=display_modules,
            positive_result_codes=positive_result_codes,
            coverage_conditions=coverage_conditions,
        )

    def to_config_model(
        self,
        payload: ProjectDataDisplayConfigPayload,
    ) -> ProjectDataDisplayConfigModel:
        return ProjectDataDisplayConfigModel(
            display_modules=list(payload.display_modules),
            positive_result_codes=list(payload.positive_result_codes),
        )

    def to_condition_models(
        self,
        payload: ProjectDataDisplayConfigPayload,
    ) -> list[ProjectCoverageConditionModel]:
        return [
            ProjectCoverageConditionModel(
                source_field_name=item.source_field_name,
                field_type=item.field_type,
                operator=item.operator,
                filter_value=item.filter_value,
                filter_value_end=item.filter_value_end,
                logic_relation=item.logic_relation or "and",
                sort_order=item.sort_order or index,
            )
            for index, item in enumerate(payload.coverage_conditions, start=1)
        ]

    def to_schema(
        self,
        *,
        config: ProjectDataDisplayConfigModel | None,
        coverage_conditions: list[ProjectCoverageConditionModel],
        display_fields: list[ProjectDisplayFieldModel],
        result_options: list[AnnotationResultOptionModel],
    ) -> ProjectDataDisplayConfig:
        display_modules = self._normalize_display_modules(
            list(config.display_modules or []) if config else []
        )
        positive_result_codes = self._normalize_positive_result_codes(
            list(config.positive_result_codes or []) if config else [],
            result_options,
        )
        field_labels = {
            item.source_field_name: clean_field_display_name(
                item.display_alias,
                item.source_field_name,
            )
            for item in display_fields
        }
        return ProjectDataDisplayConfig(
            display_modules=display_modules,
            positive_result_codes=positive_result_codes,
            coverage_conditions=[
                ProjectCoverageCondition(
                    id=item.id,
                    source_field_name=item.source_field_name,
                    field_label=field_labels.get(item.source_field_name, item.source_field_name),
                    field_type=item.field_type,
                    operator=item.operator,
                    filter_value=item.filter_value,
                    filter_value_end=item.filter_value_end,
                    logic_relation=item.logic_relation,
                    sort_order=item.sort_order,
                )
                for item in coverage_conditions
            ],
        )

    def _normalize_display_modules(self, values: list[str]) -> list[str]:
        allowed = set(DATA_DISPLAY_MODULES)
        normalized = []
        invalid = []
        for value in values:
            clean = str(value or "").strip()
            if not clean:
                continue
            if clean not in allowed:
                invalid.append(clean)
                continue
            if clean not in normalized:
                normalized.append(clean)
        if invalid:
            raise SceneMapError("INVALID_PARAM", "数据展示模块不在可选范围内")
        return normalized or default_display_modules()

    def _normalize_positive_result_codes(
        self,
        values: list[str],
        result_options: list[AnnotationResultOptionModel],
    ) -> list[str]:
        valid_codes = {item.result_code for item in result_options}
        normalized = []
        for value in values:
            clean = str(value or "").strip()
            if clean and clean not in normalized:
                normalized.append(clean)
        invalid = [item for item in normalized if item not in valid_codes]
        if invalid:
            raise SceneMapError("INVALID_PARAM", "准确结果定义必须来自当前项目标注结果")
        return normalized or infer_positive_result_codes(result_options)

    def _normalize_coverage_conditions(
        self,
        conditions: list[AnnotationConditionPayload],
        display_fields: list[ProjectDisplayFieldModel],
    ) -> list[AnnotationConditionPayload]:
        if not conditions:
            return []
        field_by_name = {item.source_field_name: item for item in display_fields}
        normalized: list[AnnotationConditionPayload] = []
        for index, item in enumerate(conditions, start=1):
            field = field_by_name.get(item.source_field_name)
            if field is None:
                raise SceneMapError(
                    "INVALID_PARAM", f"第 {index} 条覆盖样本条件：字段不属于当前项目展示字段"
                )
            try:
                value, value_end = validate_compare_value(
                    field_type=field.field_type,
                    operator=item.operator,
                    compare_value=item.filter_value,
                    compare_value_end=item.filter_value_end,
                )
                relation = normalize_logic_relation(item.logic_relation)
            except SceneMapError as exc:
                raise SceneMapError(
                    exc.code,
                    f"第 {index} 条覆盖样本条件：{exc.message}",
                    data=exc.data,
                    status_code=exc.status_code,
                ) from exc
            normalized.append(
                AnnotationConditionPayload(
                    source_field_name=field.source_field_name,
                    field_type=_project_display_field_kind(field.field_type),
                    operator=item.operator.strip(),
                    filter_value=value,
                    filter_value_end=value_end,
                    logic_relation=relation or "and",
                    sort_order=index,
                )
            )
        return normalized


def _project_display_field_kind(field_type: str) -> str:
    kind = normalize_field_kind(field_type)
    if kind == "numeric":
        return "decimal"
    if kind == "datetime":
        return "date"
    if kind == "boolean":
        return "bool"
    return "string"
