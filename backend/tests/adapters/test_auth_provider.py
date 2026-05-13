from __future__ import annotations

import pytest

from app.adapters.auth.implements.mock import MockAuthProvider
from app.core.exceptions import SceneMapError


def api_codes(snapshot) -> set[str]:
    return {item["code"] for item in snapshot.apis}


def button_codes(snapshot) -> set[str]:
    return {item["code"] for item in snapshot.buttons}


def test_mock_auth_provider_returns_three_fixed_roles() -> None:
    provider = MockAuthProvider()

    roles = provider.list_login_options()

    assert [item.role_name for item in roles] == ["通用角色", "运营人员", "管理员"]


def test_mock_auth_general_role_has_view_permissions_only() -> None:
    snapshot = MockAuthProvider().complete_login(code="general", state=None, redirect_uri="")

    assert snapshot.authenticated is True
    assert snapshot.user["display_name"] == "通用角色用户"
    assert "api.project.list" in api_codes(snapshot)
    assert "api.project.create" not in api_codes(snapshot)
    assert button_codes(snapshot) == set()


def test_mock_auth_operator_role_cannot_delete() -> None:
    snapshot = MockAuthProvider().complete_login(code="operator", state=None, redirect_uri="")

    assert "api.project.create" in api_codes(snapshot)
    assert "api.project.delete" not in api_codes(snapshot)
    assert "button.information.project.create" in button_codes(snapshot)
    assert "button.information.project.delete" not in button_codes(snapshot)


def test_mock_auth_admin_role_has_delete_permission() -> None:
    snapshot = MockAuthProvider().complete_login(code="admin", state=None, redirect_uri="")

    assert "api.project.delete" in api_codes(snapshot)
    assert "button.information.project.delete" in button_codes(snapshot)


def test_mock_auth_rejects_unknown_role() -> None:
    with pytest.raises(SceneMapError) as exc:
        MockAuthProvider().complete_login(code="unknown", state=None, redirect_uri="")

    assert exc.value.code == "AUTH_LOGIN_FAILED"
