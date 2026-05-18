from __future__ import annotations

from time import time
from urllib.parse import quote

from app.adapters.auth.base import AuthLoginOption, AuthLoginResult, AuthProvider
from app.adapters.auth.normalizer import normalize_application_user_resources
from app.adapters.auth.resource_catalog import API_RESOURCES
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot

SESSION_TTL_SECONDS = 10 * 60 * 60
MOCK_RESOURCE_TIMESTAMP = "2026-05-14T00:00:00+08:00"

ROLE_GENERAL = "general"
ROLE_OPERATOR = "operator"
ROLE_ADMIN = "admin"

ROLE_OPTIONS = [
    AuthLoginOption(
        role_code=ROLE_GENERAL,
        role_name="通用角色",
        description="普通查看类用户，可查看列表、详情和概览。",
    ),
    AuthLoginOption(
        role_code=ROLE_OPERATOR,
        role_name="运营人员",
        description="负责信息配置、规则维护和日常批次协作。",
    ),
    AuthLoginOption(
        role_code=ROLE_ADMIN,
        role_name="管理员",
        description="具备状态变更、删除和关键配置管理权限。",
    ),
]

USERS = {
    ROLE_GENERAL: {
        "user_id": "mock-user-general",
        "uid": "mock-user-general",
        "name": "mock_general",
        "display_name": "通用角色用户",
    },
    ROLE_OPERATOR: {
        "user_id": "mock-user-operator",
        "uid": "mock-user-operator",
        "name": "mock_operator",
        "display_name": "运营人员用户",
    },
    ROLE_ADMIN: {
        "user_id": "mock-user-admin",
        "uid": "mock-user-admin",
        "name": "mock_admin",
        "display_name": "管理员用户",
    },
}

APPLICATION_USERS = [
    {
        **USERS[ROLE_GENERAL],
        "title": "通用角色",
        "department_name": ["场景地图平台", "通用用户组"],
        "email": "mock_general@example.com",
    },
    {
        **USERS[ROLE_OPERATOR],
        "title": "运营人员",
        "department_name": ["场景地图平台", "运营组"],
        "email": "mock_operator@example.com",
    },
    {
        **USERS[ROLE_ADMIN],
        "title": "管理员",
        "department_name": ["场景地图平台", "管理员组"],
        "email": "mock_admin@example.com",
    },
]

ROLES = {
    ROLE_GENERAL: {
        "id": 1,
        "uid": "role.scene_map.general",
        "code": ROLE_GENERAL,
        "name": "通用角色",
        "application_name": "scene_map_platform",
    },
    ROLE_OPERATOR: {
        "id": 2,
        "uid": "role.scene_map.operator",
        "code": ROLE_OPERATOR,
        "name": "运营人员",
        "application_name": "scene_map_platform",
    },
    ROLE_ADMIN: {
        "id": 3,
        "uid": "role.scene_map.admin",
        "code": ROLE_ADMIN,
        "name": "管理员",
        "application_name": "scene_map_platform",
    },
}

MENU_RESOURCES = {
    "information": {
        "id": 100,
        "uid": "menu.information",
        "code": "menu.information",
        "menu_id": 100,
        "name": "信息配置",
        "route": "/information",
        "parent_id": 0,
        "status": True,
        "application_name": "scene_map_platform",
    },
    "projects": {
        "id": 101,
        "uid": "menu.information.projects",
        "code": "menu.information.projects",
        "menu_id": 101,
        "name": "项目信息",
        "route": "/information/projects",
        "parent_id": 100,
        "status": True,
        "application_name": "scene_map_platform",
    },
    "scenes": {
        "id": 102,
        "uid": "menu.information.scenes",
        "code": "menu.information.scenes",
        "menu_id": 102,
        "name": "场景信息",
        "route": "/information/scenes",
        "parent_id": 100,
        "status": True,
        "application_name": "scene_map_platform",
    },
    "standard_library": {
        "id": 200,
        "uid": "menu.standard_library",
        "code": "menu.standard_library",
        "menu_id": 200,
        "name": "标准规则库",
        "route": "/standard-library",
        "parent_id": 0,
        "status": True,
        "application_name": "scene_map_platform",
    },
    "annotation": {
        "id": 300,
        "uid": "menu.annotation",
        "code": "menu.annotation",
        "menu_id": 300,
        "name": "数据标注",
        "route": "/annotation",
        "parent_id": 0,
        "status": True,
        "application_name": "scene_map_platform",
    },
    "analysis": {
        "id": 400,
        "uid": "menu.analysis",
        "code": "menu.analysis",
        "menu_id": 400,
        "name": "统计分析",
        "route": "/analysis",
        "parent_id": 0,
        "status": True,
        "application_name": "scene_map_platform",
    },
}

BUTTON_RESOURCES = {
    "project_view": {
        "id": 1000,
        "uid": "button.information.project.view",
        "code": "button.information.project.view",
        "name": "查看项目信息",
        "application_menu_id": 101,
    },
    "project_create": {
        "id": 1001,
        "uid": "button.information.project.create",
        "code": "button.information.project.create",
        "name": "新增项目",
        "application_menu_id": 101,
    },
    "project_edit": {
        "id": 1002,
        "uid": "button.information.project.edit",
        "code": "button.information.project.edit",
        "name": "编辑项目",
        "application_menu_id": 101,
    },
    "project_status": {
        "id": 1003,
        "uid": "button.information.project.status",
        "code": "button.information.project.status",
        "name": "项目状态变更",
        "application_menu_id": 101,
    },
    "project_delete": {
        "id": 1004,
        "uid": "button.information.project.delete",
        "code": "button.information.project.delete",
        "name": "删除项目",
        "application_menu_id": 101,
    },
    "scene_view": {
        "id": 1100,
        "uid": "button.information.scene.view",
        "code": "button.information.scene.view",
        "name": "查看场景信息",
        "application_menu_id": 102,
    },
    "scene_create": {
        "id": 1101,
        "uid": "button.information.scene.create",
        "code": "button.information.scene.create",
        "name": "新增场景分类",
        "application_menu_id": 102,
    },
    "scene_import": {
        "id": 1102,
        "uid": "button.information.scene.import",
        "code": "button.information.scene.import",
        "name": "批量导入场景分类",
        "application_menu_id": 102,
    },
    "scene_edit": {
        "id": 1103,
        "uid": "button.information.scene.edit",
        "code": "button.information.scene.edit",
        "name": "编辑场景分类",
        "application_menu_id": 102,
    },
    "scene_delete": {
        "id": 1104,
        "uid": "button.information.scene.delete",
        "code": "button.information.scene.delete",
        "name": "删除场景分类",
        "application_menu_id": 102,
    },
    "rule_create": {
        "id": 1201,
        "uid": "button.standard_library.create",
        "code": "button.standard_library.create",
        "name": "快速创建规则",
        "application_menu_id": 200,
    },
    "rule_import": {
        "id": 1202,
        "uid": "button.standard_library.import",
        "code": "button.standard_library.import",
        "name": "批量导入规则",
        "application_menu_id": 200,
    },
    "rule_edit": {
        "id": 1203,
        "uid": "button.standard_library.edit",
        "code": "button.standard_library.edit",
        "name": "规则编辑",
        "application_menu_id": 200,
    },
    "rule_status": {
        "id": 1204,
        "uid": "button.standard_library.status",
        "code": "button.standard_library.status",
        "name": "规则状态变更",
        "application_menu_id": 200,
    },
    "rule_delete": {
        "id": 1205,
        "uid": "button.standard_library.delete",
        "code": "button.standard_library.delete",
        "name": "规则删除",
        "application_menu_id": 200,
    },
}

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
        "scene_level_1",
        "scene_level_2",
    ],
    "scene_create": [
        "scene_create",
    ],
    "scene_import": [
        "scene_import_template",
        "scene_import_validate",
        "scene_import_commit",
    ],
    "scene_edit": [
        "scene_update",
    ],
    "scene_delete": [
        "scene_delete",
    ],
}

ROLE_RESOURCE_KEYS = {
    ROLE_GENERAL: {
        "menus": ["information", "projects", "scenes"],
        "buttons": ["project_view", "scene_view"],
    },
    ROLE_OPERATOR: {
        "menus": ["information", "projects", "scenes"],
        "buttons": [
            "project_view",
            "project_create",
            "project_edit",
            "project_status",
            "scene_view",
            "scene_create",
            "scene_import",
            "scene_edit",
        ],
    },
    ROLE_ADMIN: {
        "menus": ["information", "projects", "scenes"],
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
            "scene_delete",
        ],
    },
}


def _unique_ordered(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _api_keys_for_buttons(button_keys: list[str]) -> list[str]:
    api_keys: list[str] = []
    for button_key in button_keys:
        api_keys.extend(BUTTON_API_KEYS.get(button_key, []))
    return _unique_ordered(api_keys)


ROLE_API_KEYS = {
    role_code: _api_keys_for_buttons(resources["buttons"])
    for role_code, resources in ROLE_RESOURCE_KEYS.items()
}


def _raw_iam_api_resource(api_key: str) -> dict:
    item = API_RESOURCES[api_key]
    return {
        "uid": f"IAM-{item['code']}",
        "method": item["method"],
        "route": item["route"],
    }


def _raw_iam_button_resource(button_key: str) -> dict:
    item = BUTTON_RESOURCES[button_key]
    return {
        "created_at": MOCK_RESOURCE_TIMESTAMP,
        "updated_at": MOCK_RESOURCE_TIMESTAMP,
        "description": item["name"],
        "status": True,
        **item,
    }


class MockAuthProvider(AuthProvider):
    provider_name = "mock"

    def list_login_options(self) -> list[AuthLoginOption]:
        return ROLE_OPTIONS

    def begin_login(
        self,
        *,
        role_code: str | None,
        state: str,
        redirect_uri: str,
    ) -> AuthLoginResult:
        if not role_code:
            return AuthLoginResult(redirect_url=f"/login?next={quote(state)}")
        return AuthLoginResult(session=self.complete_login(code=role_code, state=state, redirect_uri=redirect_uri))

    def complete_login(self, *, code: str, state: str | None, redirect_uri: str) -> SessionSnapshot:
        token_data = self._exchange_authorization_code(code)
        user = self._fetch_userinfo(token_data)
        roles = self._fetch_user_roles(token_data)
        menus = self._fetch_user_menus(token_data)
        buttons = self._fetch_user_buttons(token_data)
        apis = self._fetch_user_apis(token_data)
        return self.build_session(
            token_data=token_data,
            user=user,
            roles=roles,
            menus=menus,
            buttons=buttons,
            apis=apis,
        )

    def _exchange_authorization_code(self, code: str) -> dict:
        role_code = code.strip()
        if role_code not in ROLES:
            raise SceneMapError("AUTH_LOGIN_FAILED", "未知的模拟登录角色", status_code=400)
        expires_at_epoch = int(time()) + SESSION_TTL_SECONDS
        return {
            "role_code": role_code,
            "access_token": f"mock-access-token-{role_code}",
            "refresh_token": f"mock-refresh-token-{role_code}",
            "expires_in": SESSION_TTL_SECONDS,
            "expires_at_epoch": expires_at_epoch,
        }

    def _resources_for_token(self, token_data: dict) -> dict:
        return ROLE_RESOURCE_KEYS[str(token_data["role_code"])]

    def _fetch_userinfo(self, token_data: dict) -> dict:
        role_code = str(token_data["role_code"])
        return {**USERS[role_code], "role_code": role_code}

    def _fetch_user_roles(self, token_data: dict) -> list[dict]:
        role_code = str(token_data["role_code"])
        return [dict(ROLES[role_code])]

    def _fetch_user_menus(self, token_data: dict) -> list[dict]:
        resources = self._resources_for_token(token_data)
        return [dict(MENU_RESOURCES[key]) for key in resources["menus"]]

    def _fetch_user_buttons(self, token_data: dict) -> list[dict]:
        resources = self._resources_for_token(token_data)
        return [_raw_iam_button_resource(key) for key in resources["buttons"]]

    def _fetch_user_apis(self, token_data: dict) -> list[dict]:
        raw_apis = [
            _raw_iam_api_resource(key)
            for key in ROLE_API_KEYS[str(token_data["role_code"])]
        ]
        return raw_apis

    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        role_code = str(snapshot.user.get("role_code") or ROLE_GENERAL)
        refreshed = self.complete_login(code=role_code, state=None, redirect_uri="")
        refreshed.user = {**refreshed.user, **snapshot.user}
        return refreshed

    def logout(self, snapshot: SessionSnapshot | None) -> None:
        return None

    def list_application_users(self, snapshot: SessionSnapshot) -> list[dict]:
        if not snapshot.authenticated:
            raise SceneMapError("UNAUTHORIZED", "登录已失效，请重新登录", status_code=401)
        return normalize_application_user_resources(APPLICATION_USERS, provider=self.provider_name)
