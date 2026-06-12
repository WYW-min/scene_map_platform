from __future__ import annotations

import pytest

from app.adapters.auth.implements.mock import MockAuthProvider
from app.core.exceptions import SceneMapError


def api_codes(snapshot) -> set[str]:
    return {item["code"] for item in snapshot.apis}


def menu_codes(snapshot) -> set[str]:
    return {item["code"] for item in snapshot.menus}


def button_codes(snapshot) -> set[str]:
    return {item["code"] for item in snapshot.buttons}


def project_button_menu_ids(snapshot) -> set[int]:
    return {
        item["application_menu_id"]
        for item in snapshot.buttons
        if item["code"].startswith("button.information.project.")
    }


def scene_button_menu_ids(snapshot) -> set[int]:
    return {
        item["application_menu_id"]
        for item in snapshot.buttons
        if item["code"].startswith("button.information.scene.")
    }


def rule_button_menu_ids(snapshot) -> set[int]:
    return {
        item["application_menu_id"]
        for item in snapshot.buttons
        if item["code"].startswith("button.standard_library.")
    }


def annotation_button_menu_ids(snapshot) -> set[int]:
    return {
        item["application_menu_id"]
        for item in snapshot.buttons
        if item["code"].startswith("button.annotation.")
    }


def test_mock_auth_provider_returns_three_fixed_roles() -> None:
    provider = MockAuthProvider()

    roles = provider.list_login_options()

    assert [item.role_name for item in roles] == ["通用角色", "运营人员", "管理员"]


def test_mock_auth_without_role_redirects_to_mock_login() -> None:
    result = MockAuthProvider().begin_login(
        role_code=None,
        state="/annotation/batches",
        redirect_uri="",
    )

    assert result.session is None
    assert result.redirect_url == "/mock-login?next=/annotation/batches"


def test_mock_auth_general_role_has_view_and_personal_task_permissions() -> None:
    snapshot = MockAuthProvider().complete_login(code="general", state=None, redirect_uri="")

    assert snapshot.authenticated is True
    assert snapshot.user["display_name"] == "通用角色用户"
    assert menu_codes(snapshot) == {
        "menu.information",
        "menu.information.projects",
        "menu.information.scenes",
        "menu.standard_library",
        "menu.annotation",
        "menu.annotation.overview",
        "menu.annotation.management",
    }
    assert "api.project.list" in api_codes(snapshot)
    assert "api.project.detail" in api_codes(snapshot)
    assert "api.scene.list" in api_codes(snapshot)
    assert "api.rule.list" in api_codes(snapshot)
    assert "api.rule.detail" in api_codes(snapshot)
    assert "api.annotation.batch.list" in api_codes(snapshot)
    assert "api.annotation.overview" in api_codes(snapshot)
    assert "api.annotation.task.save" in api_codes(snapshot)
    assert "api.annotation.task.transfer" in api_codes(snapshot)
    assert "api.annotation.task.batch_transfer" in api_codes(snapshot)
    assert "api.annotation.assignment.complete" in api_codes(snapshot)
    assert "api.scene.create" not in api_codes(snapshot)
    assert "api.project.create" not in api_codes(snapshot)
    assert "api.rule.create" not in api_codes(snapshot)
    assert "api.annotation.batch.create" not in api_codes(snapshot)
    assert "api.annotation.batch.complete" not in api_codes(snapshot)
    assert "api.annotation.quality.save" not in api_codes(snapshot)
    assert button_codes(snapshot) == {
        "button.information.project.view",
        "button.information.scene.view",
        "button.standard_library.view",
        "button.annotation.overview.view",
        "button.annotation.view",
        "button.annotation.annotate",
        "button.annotation.transfer",
        "button.annotation.assignment.complete",
    }


def test_mock_auth_operator_role_cannot_delete() -> None:
    snapshot = MockAuthProvider().complete_login(code="operator", state=None, redirect_uri="")

    assert "api.project.create" in api_codes(snapshot)
    assert "api.project.update" in api_codes(snapshot)
    assert "api.project.disable" in api_codes(snapshot)
    assert "api.project.delete" not in api_codes(snapshot)
    assert "api.scene.create" in api_codes(snapshot)
    assert "api.scene.update" in api_codes(snapshot)
    assert "api.scene.delete" not in api_codes(snapshot)
    assert "api.rule.create" in api_codes(snapshot)
    assert "api.rule.update" in api_codes(snapshot)
    assert "api.rule.publish" in api_codes(snapshot)
    assert "api.rule.delete" not in api_codes(snapshot)
    assert "api.annotation.batch.create" in api_codes(snapshot)
    assert "api.annotation.batch.complete" in api_codes(snapshot)
    assert "api.annotation.assignment.complete" in api_codes(snapshot)
    assert "api.annotation.batch.delete" not in api_codes(snapshot)
    assert "button.information.project.view" in button_codes(snapshot)
    assert "button.information.project.create" in button_codes(snapshot)
    assert "button.information.project.delete" not in button_codes(snapshot)
    assert "button.information.scene.create" in button_codes(snapshot)
    assert "button.information.scene.delete" not in button_codes(snapshot)
    assert "button.standard_library.create" in button_codes(snapshot)
    assert "button.standard_library.status" in button_codes(snapshot)
    assert "button.standard_library.delete" not in button_codes(snapshot)
    assert "button.annotation.overview.view" in button_codes(snapshot)
    assert "button.annotation.create" in button_codes(snapshot)
    assert "button.annotation.batch.complete" in button_codes(snapshot)
    assert "button.annotation.assignment.complete" in button_codes(snapshot)
    assert "button.annotation.delete" not in button_codes(snapshot)


def test_mock_auth_admin_role_has_delete_permission() -> None:
    snapshot = MockAuthProvider().complete_login(code="admin", state=None, redirect_uri="")

    assert "api.project.delete" in api_codes(snapshot)
    assert "api.scene.delete" in api_codes(snapshot)
    assert "api.rule.delete" in api_codes(snapshot)
    assert "api.annotation.batch.delete" in api_codes(snapshot)
    assert "button.information.project.delete" in button_codes(snapshot)
    assert "button.information.scene.delete" in button_codes(snapshot)
    assert "button.standard_library.delete" in button_codes(snapshot)
    assert "button.annotation.delete" in button_codes(snapshot)


def test_mock_auth_application_users_use_mock_role_users() -> None:
    provider = MockAuthProvider()
    snapshot = provider.complete_login(code="admin", state=None, redirect_uri="")

    users = provider.list_application_users(snapshot)

    assert [item["display_name"] for item in users] == [
        "通用角色用户",
        "运营人员用户",
        "管理员用户",
    ]
    assert {item["external_uid"] for item in users} == {
        "mock-user-general",
        "mock-user-operator",
        "mock-user-admin",
    }
    assert "张三" not in {item["display_name"] for item in users}
    assert "李四" not in {item["display_name"] for item in users}


def test_mock_auth_api_permissions_match_final_iam_api_list() -> None:
    snapshot = MockAuthProvider().complete_login(code="operator", state=None, redirect_uri="")

    assert "button.information.project.status" in button_codes(snapshot)
    assert {"api.project.enable", "api.project.disable"}.issubset(api_codes(snapshot))
    assert {
        "api.import_job.template",
        "api.import_job.validate",
        "api.import_job.start",
        "api.import_job.resume",
        "api.import_job.pause",
        "api.import_job.reset",
        "api.import_job.cancel",
        "api.import_job.detail",
    }.issubset(api_codes(snapshot))


def test_mock_auth_buttons_keep_application_menu_id() -> None:
    snapshot = MockAuthProvider().complete_login(code="admin", state=None, redirect_uri="")
    project_menu_id = next(
        item["menu_id"] for item in snapshot.menus if item["code"] == "menu.information.projects"
    )
    scene_menu_id = next(
        item["menu_id"] for item in snapshot.menus if item["code"] == "menu.information.scenes"
    )
    rule_menu_id = next(
        item["menu_id"] for item in snapshot.menus if item["code"] == "menu.standard_library"
    )
    annotation_overview_menu_id = next(
        item["menu_id"] for item in snapshot.menus if item["code"] == "menu.annotation.overview"
    )
    annotation_management_menu_id = next(
        item["menu_id"] for item in snapshot.menus if item["code"] == "menu.annotation.management"
    )

    assert project_button_menu_ids(snapshot) == {project_menu_id}
    assert scene_button_menu_ids(snapshot) == {scene_menu_id}
    assert rule_button_menu_ids(snapshot) == {rule_menu_id}
    assert annotation_button_menu_ids(snapshot) == {
        annotation_overview_menu_id,
        annotation_management_menu_id,
    }
    for item in snapshot.buttons:
        assert "description" in item
        assert item["status"] is True
        assert "created_at" in item
        assert "updated_at" in item


def test_mock_auth_rejects_unknown_role() -> None:
    with pytest.raises(SceneMapError) as exc:
        MockAuthProvider().complete_login(code="unknown", state=None, redirect_uri="")

    assert exc.value.code == "AUTH_LOGIN_FAILED"
