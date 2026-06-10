from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from app.domains.enums import (
    ANNOTATION_CONDITION_TYPE_OPTIONS,
    ANNOTATION_QUALITY_DECISION_OPTIONS,
    ANNOTATION_QUALITY_RESULT_OPTIONS,
    ANNOTATION_TASK_ASSIGNMENT_OPERATION_TYPE_OPTIONS,
    ANNOTATION_TASK_STATUS_OPTIONS,
    AUDIT_MODULE_CODE_OPTIONS,
    AUDIT_OPERATION_RESULT_OPTIONS,
    AUDIT_OPERATION_TYPE_OPTIONS,
    AUDIT_TARGET_TYPE_OPTIONS,
    FILE_ASSET_STATUS_OPTIONS,
    IMPORT_JOB_STATUS_OPTIONS,
    IMPORT_JOB_TYPE_OPTIONS,
    SCENE_CATEGORY_STATUS_OPTIONS,
)


def test_annotation_task_status_includes_rework_status() -> None:
    assert _option_values(ANNOTATION_TASK_STATUS_OPTIONS) == {
        "unannotated",
        "annotated",
        "rejected",
    }


def test_annotation_and_audit_enum_options_match_seed_migration() -> None:
    migration = _load_migration("20260601_003_annotation_audit_system_enums.py")
    dict_items = {
        dict_code: {item_value for item_value, *_rest in items}
        for dict_code, _dict_name, _description, items in migration.DICT_TYPES
    }

    assert dict_items["annotation_condition_type"] == _option_values(
        ANNOTATION_CONDITION_TYPE_OPTIONS
    )
    assert dict_items["annotation_task_assignment_operation_type"] == _option_values(
        ANNOTATION_TASK_ASSIGNMENT_OPERATION_TYPE_OPTIONS
    )
    assert dict_items["annotation_quality_result"] == _option_values(
        ANNOTATION_QUALITY_RESULT_OPTIONS
    )
    assert dict_items["annotation_quality_decision"] == _option_values(
        ANNOTATION_QUALITY_DECISION_OPTIONS
    )
    assert dict_items["audit_operation_result"] == _option_values(AUDIT_OPERATION_RESULT_OPTIONS)
    assert dict_items["audit_operation_type"] == _option_values(AUDIT_OPERATION_TYPE_OPTIONS)
    latest_migration = _load_migration("20260605_001_add_import_job_tables.py")
    latest_dict_items = {
        dict_code: {item_value for item_value, *_rest in items}
        for dict_code, _dict_name, _description, items in latest_migration.DICT_TYPES
    }
    file_asset_migration = _load_migration("20260609_003_file_asset_active_scope_cleanup.py")
    scene_status_migration = _load_migration("20260610_001_add_scene_category_status.py")
    assert (
        dict_items["audit_target_type"]
        - {"scene_category_import", "standard_rule_import"}
        | {"import_job"}
    ) == _option_values(AUDIT_TARGET_TYPE_OPTIONS)
    assert dict_items["audit_module_code"] == _option_values(AUDIT_MODULE_CODE_OPTIONS)
    assert latest_dict_items["import_job_type"] == _option_values(IMPORT_JOB_TYPE_OPTIONS)
    assert latest_dict_items["import_job_status"] == _option_values(IMPORT_JOB_STATUS_OPTIONS)
    assert {
        item_value for item_value, *_rest in file_asset_migration.FILE_ASSET_STATUS_ITEMS
    } == _option_values(FILE_ASSET_STATUS_OPTIONS)
    assert {
        item_value for item_value, *_rest in scene_status_migration.SCENE_CATEGORY_STATUS_ITEMS
    } == _option_values(SCENE_CATEGORY_STATUS_OPTIONS)


def _option_values(options) -> set[str]:
    return {item.value for item in options}


def _load_migration(filename: str) -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "migration" / "versions" / filename
    spec = importlib.util.spec_from_file_location("system_enum_seed_migration", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
