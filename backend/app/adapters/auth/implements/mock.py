from __future__ import annotations

from time import time
from urllib.parse import quote

from app.adapters.auth.base import AuthHealthStatus, AuthLoginOption, AuthLoginResult
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot

SESSION_TTL_SECONDS = 10 * 60 * 60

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
        "route": "/information/projects",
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

API_RESOURCES = {
    "project_list": {
        "uid": "api.project.list",
        "code": "api.project.list",
        "method": "GET",
        "route": "/api/v1/projects",
        "name": "项目列表",
    },
    "project_options": {
        "uid": "api.project.options",
        "code": "api.project.options",
        "method": "GET",
        "route": "/api/v1/projects/options",
        "name": "项目选项",
    },
    "project_detail": {
        "uid": "api.project.detail",
        "code": "api.project.detail",
        "method": "GET",
        "route": "/api/v1/projects/{project_id}",
        "name": "项目详情",
    },
    "project_data_sources": {
        "uid": "api.project.data_sources",
        "code": "api.project.data_sources",
        "method": "GET",
        "route": "/api/v1/projects/data-sources",
        "name": "依赖数据源列表",
    },
    "project_data_source_fields": {
        "uid": "api.project.data_source_fields",
        "code": "api.project.data_source_fields",
        "method": "GET",
        "route": "/api/v1/projects/data-source-fields",
        "name": "数据源字段列表查询",
    },
    "project_source_fields": {
        "uid": "api.project.source_fields",
        "code": "api.project.source_fields",
        "method": "GET",
        "route": "/api/v1/projects/{project_id}/data-source/fields",
        "name": "项目数据源字段快照查询",
    },
    "project_create": {
        "uid": "api.project.create",
        "code": "api.project.create",
        "method": "POST",
        "route": "/api/v1/projects",
        "name": "新增项目",
    },
    "project_update": {
        "uid": "api.project.update",
        "code": "api.project.update",
        "method": "PATCH",
        "route": "/api/v1/projects/{project_id}",
        "name": "编辑项目",
    },
    "project_enable": {
        "uid": "api.project.enable",
        "code": "api.project.enable",
        "method": "POST",
        "route": "/api/v1/projects/{project_id}/enable",
        "name": "启用项目",
    },
    "project_disable": {
        "uid": "api.project.disable",
        "code": "api.project.disable",
        "method": "POST",
        "route": "/api/v1/projects/{project_id}/disable",
        "name": "停用项目",
    },
    "project_delete": {
        "uid": "api.project.delete",
        "code": "api.project.delete",
        "method": "POST",
        "route": "/api/v1/projects/{project_id}/delete",
        "name": "删除项目",
    },
    "scene_list": {
        "uid": "api.scene.list",
        "code": "api.scene.list",
        "method": "GET",
        "route": "/api/v1/scene-categories",
        "name": "场景分类列表",
    },
    "scene_level_1": {
        "uid": "api.scene.level_1",
        "code": "api.scene.level_1",
        "method": "GET",
        "route": "/api/v1/scene-categories/level-1",
        "name": "一级分类候选",
    },
    "scene_level_2": {
        "uid": "api.scene.level_2",
        "code": "api.scene.level_2",
        "method": "GET",
        "route": "/api/v1/scene-categories/level-1/{level_1_id}/level-2",
        "name": "二级分类候选",
    },
    "scene_create": {
        "uid": "api.scene.create",
        "code": "api.scene.create",
        "method": "POST",
        "route": "/api/v1/scene-categories",
        "name": "新增场景分类",
    },
    "scene_update": {
        "uid": "api.scene.update",
        "code": "api.scene.update",
        "method": "PATCH",
        "route": "/api/v1/scene-categories/level-3/{level_3_id}",
        "name": "编辑场景分类",
    },
    "scene_delete": {
        "uid": "api.scene.delete",
        "code": "api.scene.delete",
        "method": "POST",
        "route": "/api/v1/scene-categories/level-3/{level_3_id}/delete",
        "name": "删除场景分类",
    },
    "scene_import_template": {
        "uid": "api.scene.import_template",
        "code": "api.scene.import_template",
        "method": "GET",
        "route": "/api/v1/scene-categories/import-template",
        "name": "下载场景分类导入模板",
    },
    "scene_import_validate": {
        "uid": "api.scene.import_validate",
        "code": "api.scene.import_validate",
        "method": "POST",
        "route": "/api/v1/scene-categories/import/validate",
        "name": "校验场景分类导入",
    },
    "scene_import_commit": {
        "uid": "api.scene.import_commit",
        "code": "api.scene.import_commit",
        "method": "POST",
        "route": "/api/v1/scene-categories/import/commit",
        "name": "写入场景分类导入",
    },
}

VIEW_API_KEYS = {
    "project_list",
    "project_options",
    "project_detail",
    "scene_list",
}

OPERATOR_API_KEYS = VIEW_API_KEYS | {
    "project_data_sources",
    "project_data_source_fields",
    "project_source_fields",
    "project_create",
    "project_update",
    "project_enable",
    "project_disable",
    "scene_level_1",
    "scene_level_2",
    "scene_create",
    "scene_update",
    "scene_import_template",
    "scene_import_validate",
    "scene_import_commit",
}

ADMIN_API_KEYS = OPERATOR_API_KEYS | {
    "project_delete",
    "scene_delete",
}

ROLE_RESOURCE_KEYS = {
    ROLE_GENERAL: {
        "menus": ["information", "projects", "scenes", "standard_library", "analysis"],
        "buttons": [],
        "apis": sorted(VIEW_API_KEYS),
    },
    ROLE_OPERATOR: {
        "menus": [
            "information",
            "projects",
            "scenes",
            "standard_library",
            "annotation",
            "analysis",
        ],
        "buttons": [
            "project_create",
            "project_edit",
            "project_status",
            "scene_create",
            "scene_import",
            "scene_edit",
            "rule_create",
            "rule_import",
            "rule_edit",
            "rule_status",
        ],
        "apis": sorted(OPERATOR_API_KEYS),
    },
    ROLE_ADMIN: {
        "menus": [
            "information",
            "projects",
            "scenes",
            "standard_library",
            "annotation",
            "analysis",
        ],
        "buttons": sorted(BUTTON_RESOURCES),
        "apis": sorted(ADMIN_API_KEYS),
    },
}


class MockAuthProvider:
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
        role_code = code.strip()
        if role_code not in ROLES:
            raise SceneMapError("AUTH_LOGIN_FAILED", "未知的模拟登录角色", status_code=400)
        resources = ROLE_RESOURCE_KEYS[role_code]
        return SessionSnapshot(
            authenticated=True,
            user={**USERS[role_code], "role_code": role_code},
            roles=[ROLES[role_code]],
            menus=[MENU_RESOURCES[key] for key in resources["menus"]],
            buttons=[BUTTON_RESOURCES[key] for key in resources["buttons"]],
            apis=[API_RESOURCES[key] for key in resources["apis"]],
            provider=self.provider_name,
            access_token=f"mock-access-token-{role_code}",
            refresh_token=f"mock-refresh-token-{role_code}",
            expires_at_epoch=int(time()) + SESSION_TTL_SECONDS,
        )

    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        role_code = str(snapshot.user.get("role_code") or ROLE_GENERAL)
        refreshed = self.complete_login(code=role_code, state=None, redirect_uri="")
        refreshed.user = {**refreshed.user, **snapshot.user}
        return refreshed

    def logout(self, snapshot: SessionSnapshot | None) -> None:
        return None

    def health_check(self) -> AuthHealthStatus:
        return AuthHealthStatus(
            provider=self.provider_name,
            status="healthy",
            latency_ms=0.0,
            detail={"source": "local mock permission snapshot"},
        )
