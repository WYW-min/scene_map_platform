from __future__ import annotations

from sqlalchemy.exc import IntegrityError


PROJECT_INTEGRITY_CONSTRAINTS = (
    "uq_scm_project_project_code",
    "uq_scm_project_active_name",
    "uq_scm_project_data_source_project",
    "uq_scm_project_display_field_project_field",
    "uq_scm_project_annotation_item_project_field",
    "uq_scm_project_annotation_result_option_project_code",
    "uq_scm_project_annotation_result_option_project_name",
    "uq_scm_project_data_source_field_snapshot_field",
)


def project_integrity_constraint_name(exc: IntegrityError) -> str:
    text = str(getattr(exc, "orig", exc))
    for marker in PROJECT_INTEGRITY_CONSTRAINTS:
        if marker in text:
            return marker
    return ""


def project_integrity_message(exc: IntegrityError) -> str:
    constraint = project_integrity_constraint_name(exc)
    if constraint == "uq_scm_project_project_code":
        return "项目业务编号重复，请检查数据库业务编号流水"
    if constraint == "uq_scm_project_active_name":
        return "项目名称已存在，请使用其他名称"
    if constraint == "uq_scm_project_display_field_project_field":
        return "任务列表展示字段不能重复"
    if constraint == "uq_scm_project_annotation_item_project_field":
        return "标注项不能选择重复字段"
    if constraint in {
        "uq_scm_project_annotation_result_option_project_code",
        "uq_scm_project_annotation_result_option_project_name",
    }:
        return "标注结果不能重复"
    return "项目名称或配置项重复"
