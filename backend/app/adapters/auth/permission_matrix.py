from __future__ import annotations

from dataclasses import dataclass

from app.adapters.auth.resource_catalog import API_RESOURCES, BUTTON_RESOURCES, MENU_RESOURCES

ROLE_GENERAL = "general"
ROLE_OPERATOR = "operator"
ROLE_ADMIN = "admin"


@dataclass(frozen=True)
class PermissionContract:
    role_code: str
    expected_buttons: frozenset[str]
    expected_apis: frozenset[str]
    forbidden_buttons: frozenset[str]
    forbidden_apis: frozenset[str]


@dataclass(frozen=True)
class ModulePermissionSpec:
    module_code: str
    required_menu_keys: frozenset[str]
    menu_key: str
    button_keys: frozenset[str]


BUTTON_API_KEYS = {
    "project_view": [
        "project_list",
        "project_options",
        "project_detail",
    ],
    "project_create": [
        "project_data_sources",
        "project_data_source_fields",
        "project_create",
    ],
    "project_edit": [
        "project_detail",
        "project_data_sources",
        "project_source_fields",
        "project_update",
    ],
    "project_status": [
        "project_enable",
        "project_disable",
    ],
    "project_delete": [
        "project_delete",
    ],
    "scene_view": [
        "project_options",
        "scene_list",
        "scene_image_content",
        "scene_level_1",
        "scene_level_2",
    ],
    "scene_create": [
        "scene_create",
    ],
    "scene_import": [
        "import_job_template",
        "import_job_validate",
        "import_job_start",
        "import_job_resume",
        "import_job_pause",
        "import_job_reset",
        "import_job_cancel",
        "import_job_detail",
    ],
    "scene_edit": [
        "scene_update",
    ],
    "scene_status": [
        "scene_online",
        "scene_offline",
    ],
    "scene_delete": [
        "scene_delete",
    ],
    "rule_view": [
        "project_options",
        "rule_category_paths",
        "rule_field_candidates",
        "rule_list",
        "rule_detail",
    ],
    "rule_create": [
        "rule_create",
    ],
    "rule_import": [
        "import_job_template",
        "import_job_validate",
        "import_job_start",
        "import_job_resume",
        "import_job_pause",
        "import_job_reset",
        "import_job_cancel",
        "import_job_detail",
    ],
    "rule_edit": [
        "rule_update",
    ],
    "rule_status": [
        "rule_publish",
        "rule_offline",
    ],
    "rule_delete": [
        "rule_delete",
    ],
    "annotation_overview_view": [
        "project_options",
        "annotation_overview",
    ],
    "annotation_view": [
        "project_options",
        "annotation_batch_list",
        "annotation_batch_detail",
        "annotation_batch_tasks",
        "annotation_batch_assignment_summary",
        "annotation_task_detail",
        "annotation_quality_detail",
    ],
    "annotation_create": [
        "annotation_batch_sample_count",
        "annotation_batch_create",
    ],
    "annotation_publish": [
        "annotation_batch_assignment_preview",
        "annotation_batch_publish",
    ],
    "annotation_annotate": [
        "annotation_task_save",
    ],
    "annotation_transfer": [
        "annotation_task_transfer",
        "annotation_batch_task_transfer",
    ],
    "annotation_batch_complete": [
        "annotation_batch_complete",
    ],
    "annotation_assignment_complete": [
        "annotation_assignment_complete",
    ],
    "annotation_quality": [
        "annotation_quality_package_count",
        "annotation_quality_package",
        "annotation_quality_save",
        "annotation_quality_reject",
    ],
    "annotation_close": [
        "annotation_batch_close",
    ],
    "annotation_delete": [
        "annotation_batch_delete",
    ],
}

ROLE_RESOURCE_KEYS = {
    ROLE_GENERAL: {
        "menus": [
            "information",
            "projects",
            "scenes",
            "standard_library",
            "annotation",
            "annotation_overview",
            "annotation_management",
        ],
        "buttons": [
            "project_view",
            "scene_view",
            "rule_view",
            "annotation_overview_view",
            "annotation_view",
            "annotation_annotate",
            "annotation_transfer",
            "annotation_assignment_complete",
        ],
    },
    ROLE_OPERATOR: {
        "menus": [
            "information",
            "projects",
            "scenes",
            "standard_library",
            "annotation",
            "annotation_overview",
            "annotation_management",
        ],
        "buttons": [
            "project_view",
            "project_create",
            "project_edit",
            "project_status",
            "scene_view",
            "scene_create",
            "scene_import",
            "scene_edit",
            "scene_status",
            "rule_view",
            "rule_create",
            "rule_import",
            "rule_edit",
            "rule_status",
            "annotation_overview_view",
            "annotation_view",
            "annotation_create",
            "annotation_publish",
            "annotation_annotate",
            "annotation_transfer",
            "annotation_batch_complete",
            "annotation_assignment_complete",
            "annotation_quality",
            "annotation_close",
        ],
    },
    ROLE_ADMIN: {
        "menus": [
            "information",
            "projects",
            "scenes",
            "standard_library",
            "annotation",
            "annotation_overview",
            "annotation_management",
        ],
        "buttons": [
            "project_view",
            "project_create",
            "project_edit",
            "project_status",
            "project_delete",
            "scene_view",
            "scene_create",
            "scene_import",
            "scene_edit",
            "scene_status",
            "scene_delete",
            "rule_view",
            "rule_create",
            "rule_import",
            "rule_edit",
            "rule_status",
            "rule_delete",
            "annotation_overview_view",
            "annotation_view",
            "annotation_create",
            "annotation_publish",
            "annotation_annotate",
            "annotation_transfer",
            "annotation_batch_complete",
            "annotation_assignment_complete",
            "annotation_quality",
            "annotation_close",
            "annotation_delete",
        ],
    },
}

MODULE_PERMISSION_SPECS = (
    ModulePermissionSpec(
        module_code="information_project",
        required_menu_keys=frozenset({"information", "projects"}),
        menu_key="projects",
        button_keys=frozenset(
            {
                "project_view",
                "project_create",
                "project_edit",
                "project_status",
                "project_delete",
            }
        ),
    ),
    ModulePermissionSpec(
        module_code="information_scene",
        required_menu_keys=frozenset({"information", "scenes"}),
        menu_key="scenes",
        button_keys=frozenset(
            {
                "scene_view",
                "scene_create",
                "scene_import",
                "scene_edit",
                "scene_status",
                "scene_delete",
            }
        ),
    ),
    ModulePermissionSpec(
        module_code="standard_rule",
        required_menu_keys=frozenset({"standard_library"}),
        menu_key="standard_library",
        button_keys=frozenset(
            {
                "rule_view",
                "rule_create",
                "rule_import",
                "rule_edit",
                "rule_status",
                "rule_delete",
            }
        ),
    ),
    ModulePermissionSpec(
        module_code="annotation_overview",
        required_menu_keys=frozenset({"annotation", "annotation_overview"}),
        menu_key="annotation_overview",
        button_keys=frozenset({"annotation_overview_view"}),
    ),
    ModulePermissionSpec(
        module_code="annotation_management",
        required_menu_keys=frozenset({"annotation", "annotation_management"}),
        menu_key="annotation_management",
        button_keys=frozenset(
            {
                "annotation_view",
                "annotation_create",
                "annotation_publish",
                "annotation_annotate",
                "annotation_transfer",
                "annotation_batch_complete",
                "annotation_assignment_complete",
                "annotation_quality",
                "annotation_close",
                "annotation_delete",
            }
        ),
    ),
)


def unique_ordered(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def api_keys_for_buttons(button_keys: list[str]) -> list[str]:
    api_keys: list[str] = []
    for button_key in button_keys:
        api_keys.extend(BUTTON_API_KEYS.get(button_key, []))
    return unique_ordered(api_keys)


def api_codes_for_keys(api_keys: set[str] | frozenset[str] | list[str]) -> frozenset[str]:
    return frozenset(API_RESOURCES[key]["code"] for key in api_keys)


def button_codes_for_keys(button_keys: set[str] | frozenset[str] | list[str]) -> frozenset[str]:
    return frozenset(BUTTON_RESOURCES[key]["code"] for key in button_keys)


def menu_codes_for_keys(menu_keys: set[str] | frozenset[str] | list[str]) -> frozenset[str]:
    return frozenset(MENU_RESOURCES[key]["code"] for key in menu_keys)


def module_api_keys(module_spec: ModulePermissionSpec) -> frozenset[str]:
    return frozenset(api_keys_for_buttons(list(module_spec.button_keys)))


def module_button_codes(module_spec: ModulePermissionSpec) -> frozenset[str]:
    return button_codes_for_keys(module_spec.button_keys)


def module_api_codes(module_spec: ModulePermissionSpec) -> frozenset[str]:
    return api_codes_for_keys(module_api_keys(module_spec))


ROLE_API_KEYS = {
    role_code: api_keys_for_buttons(resources["buttons"])
    for role_code, resources in ROLE_RESOURCE_KEYS.items()
}


def _contract_for_role(role_code: str) -> PermissionContract:
    expected_buttons = button_codes_for_keys(ROLE_RESOURCE_KEYS[role_code]["buttons"])
    expected_apis = api_codes_for_keys(ROLE_API_KEYS[role_code])
    all_module_buttons: set[str] = set()
    all_module_apis: set[str] = set()
    for module_spec in MODULE_PERMISSION_SPECS:
        all_module_buttons.update(module_button_codes(module_spec))
        all_module_apis.update(module_api_codes(module_spec))
    return PermissionContract(
        role_code=role_code,
        expected_buttons=expected_buttons,
        expected_apis=expected_apis,
        forbidden_buttons=frozenset(all_module_buttons - expected_buttons),
        forbidden_apis=frozenset(all_module_apis - expected_apis),
    )


ROLE_PERMISSION_CONTRACTS = tuple(
    _contract_for_role(role_code)
    for role_code in (ROLE_GENERAL, ROLE_OPERATOR, ROLE_ADMIN)
)
