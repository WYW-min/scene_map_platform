from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.adapters.auth.implements.unified import UnifiedAuthProvider
from app.core.config import settings
from app.core.session_store import SessionSnapshot

pytestmark = pytest.mark.skipif(
    os.getenv("SCENE_MAP_RUN_EXTERNAL_TESTS") != "1",
    reason="external auth center tests are opt-in",
)


IAM_PASSWORD_AES_KEY = b"vWPkwWNCgcYzmTtFyTywQEDzxeorRLep"
OAUTH_SCOPE = "openid profile"
PROJECT_MENU_CODE = "menu.information.projects"
PROJECT_BUTTON_PREFIX = "button.information.project."
SCENE_MENU_CODE = "menu.information.scenes"
SCENE_BUTTON_PREFIX = "button.information.scene."


@dataclass(frozen=True)
class PermissionContract:
    role_code: str
    expected_buttons: frozenset[str]
    expected_apis: frozenset[str]
    forbidden_buttons: frozenset[str] = field(default_factory=frozenset)
    forbidden_apis: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class AuthTestAccount:
    role_code: str
    username: str
    password: str


ROLE_CONTRACTS = (
    PermissionContract(
        role_code="general",
        expected_buttons=frozenset(
            {
                "button.information.project.view",
                "button.information.scene.view",
            }
        ),
        expected_apis=frozenset(
            {
                "api.project.list",
                "api.project.options",
                "api.project.detail",
                "api.scene.list",
                "api.scene.level_1",
                "api.scene.level_2",
            }
        ),
        forbidden_buttons=frozenset(
            {
                "button.information.project.create",
                "button.information.project.edit",
                "button.information.project.status",
                "button.information.project.delete",
                "button.information.scene.create",
                "button.information.scene.import",
                "button.information.scene.edit",
                "button.information.scene.delete",
            }
        ),
        forbidden_apis=frozenset(
            {
                "api.project.create",
                "api.project.update",
                "api.project.delete",
                "api.scene.create",
                "api.scene.update",
                "api.scene.delete",
            }
        ),
    ),
    PermissionContract(
        role_code="operator",
        expected_buttons=frozenset(
            {
                "button.information.project.view",
                "button.information.project.create",
                "button.information.project.edit",
                "button.information.project.status",
                "button.information.scene.view",
                "button.information.scene.create",
                "button.information.scene.import",
                "button.information.scene.edit",
            }
        ),
        expected_apis=frozenset(
            {
                "api.project.create",
                "api.project.update",
                "api.project.enable",
                "api.project.disable",
                "api.scene.list",
                "api.scene.level_1",
                "api.scene.level_2",
                "api.scene.create",
                "api.scene.update",
                "api.scene.import_template",
                "api.scene.import_validate",
                "api.scene.import_commit",
            }
        ),
        forbidden_buttons=frozenset(
            {"button.information.project.delete", "button.information.scene.delete"}
        ),
        forbidden_apis=frozenset({"api.project.delete", "api.scene.delete"}),
    ),
    PermissionContract(
        role_code="admin",
        expected_buttons=frozenset(
            {
                "button.information.project.view",
                "button.information.project.create",
                "button.information.project.edit",
                "button.information.project.status",
                "button.information.project.delete",
                "button.information.scene.view",
                "button.information.scene.create",
                "button.information.scene.import",
                "button.information.scene.edit",
                "button.information.scene.delete",
            }
        ),
        expected_apis=frozenset(
            {
                "api.project.create",
                "api.project.update",
                "api.project.delete",
                "api.scene.list",
                "api.scene.level_1",
                "api.scene.level_2",
                "api.scene.create",
                "api.scene.update",
                "api.scene.delete",
                "api.scene.import_template",
                "api.scene.import_validate",
                "api.scene.import_commit",
            }
        ),
    ),
)


def _setting_or_env(name: str) -> str:
    return os.getenv(name) or str(getattr(settings, name.lower(), "") or "")


def _required_setting(name: str) -> str:
    value = _setting_or_env(name)
    if value:
        return value
    pytest.skip(f"{name} is not configured")
    raise AssertionError("pytest.skip should stop execution")


def _redirect_uri() -> str:
    configured = _setting_or_env("SCENE_MAP_AUTH_TEST_REDIRECT_URI")
    if configured:
        return configured
    return f"{settings.public_base_url.rstrip('/')}/api/auth/callback"


def _test_account(role_code: str) -> AuthTestAccount:
    env_prefix = f"SCENE_MAP_AUTH_TEST_{role_code.upper()}"
    return AuthTestAccount(
        role_code=role_code,
        username=_required_setting(f"{env_prefix}_USERNAME"),
        password=_required_setting(f"{env_prefix}_PASSWORD"),
    )


def _oauth_params(*, state: str, redirect_uri: str) -> dict[str, str]:
    return {
        "client_id": _required_setting("SCENE_MAP_AUTH_CLIENT_ID"),
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": OAUTH_SCOPE,
        "state": state,
    }


def _encrypt_iam_password(password: str) -> str:
    iv = secrets.token_bytes(16)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(password.encode("utf-8")) + padder.finalize()
    encryptor = Cipher(algorithms.AES(IAM_PASSWORD_AES_KEY), modes.CBC(iv)).encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    return base64.b64encode(iv + ciphertext).decode("ascii")


def _json_or_fail(response: httpx.Response, *, action: str) -> Any:
    try:
        return response.json()
    except ValueError:
        pytest.fail(f"{action}返回了非 JSON 响应：HTTP {response.status_code}")
        raise AssertionError("pytest.fail should stop execution")


def _unwrap_login_code(payload: Any) -> str:
    if not isinstance(payload, dict):
        pytest.fail("认证中心登录接口返回了非对象 JSON")
    status = str(payload.get("status") or "").lower()
    if status == "ok" and isinstance(payload.get("data"), str) and payload["data"]:
        return payload["data"]

    message = str(payload.get("error") or payload.get("msg") or "认证中心登录失败")
    if "应用禁止使用账号密码登录" in message:
        pytest.fail(
            "认证中心应用禁止使用账号密码登录，"
            "请在应用配置中开启账号密码登录后重跑。"
        )
    pytest.fail(f"认证中心登录接口未返回授权码：{message}")
    raise AssertionError("pytest.fail should stop execution")


def _request_authorization_code(account: AuthTestAccount) -> tuple[str, str]:
    redirect_uri = _redirect_uri()
    params = _oauth_params(
        state=f"scene-map-contract-{account.role_code}",
        redirect_uri=redirect_uri,
    )

    with httpx.Client(
        base_url=settings.auth_base_url.rstrip("/"),
        timeout=settings.auth_http_timeout_seconds,
        follow_redirects=True,
    ) as client:
        authorize_response = client.get("/login/oauth/authorize", params=params)
        authorize_response.raise_for_status()
        login_response = client.post(
            "/api/login",
            params=params,
            json={
                "type": "code",
                "application": "",
                "username": account.username,
                "password": _encrypt_iam_password(account.password),
            },
        )
        login_response.raise_for_status()

    login_payload = _json_or_fail(login_response, action="账号密码登录")
    return _unwrap_login_code(login_payload), redirect_uri


def _oauth_session(role_code: str) -> SessionSnapshot:
    _required_setting("SCENE_MAP_AUTH_CLIENT_SECRET")
    code, redirect_uri = _request_authorization_code(_test_account(role_code))
    return UnifiedAuthProvider().complete_login(
        code=code, state=None, redirect_uri=redirect_uri
    )


def _resource_codes(items: list[dict]) -> set[str]:
    return {str(item.get("code")) for item in items if item.get("code")}


def _assert_information_permissions(
    snapshot: SessionSnapshot, contract: PermissionContract
) -> None:
    menu_codes = _resource_codes(snapshot.menus)
    button_codes = _resource_codes(snapshot.buttons)
    api_codes = _resource_codes(snapshot.apis)
    project_menu_ids = {
        item.get("id")
        for item in snapshot.menus
        if item.get("code") == PROJECT_MENU_CODE
    }
    project_button_menu_ids = {
        item.get("application_menu_id")
        for item in snapshot.buttons
        if str(item.get("code") or "").startswith(PROJECT_BUTTON_PREFIX)
    }
    scene_menu_ids = {
        item.get("id")
        for item in snapshot.menus
        if item.get("code") == SCENE_MENU_CODE
    }
    scene_button_menu_ids = {
        item.get("application_menu_id")
        for item in snapshot.buttons
        if str(item.get("code") or "").startswith(SCENE_BUTTON_PREFIX)
    }

    assert snapshot.user
    required_menus = {"menu.information", PROJECT_MENU_CODE, SCENE_MENU_CODE}
    assert not (required_menus - menu_codes), (
        f"认证中心缺少菜单权限: {sorted(required_menus - menu_codes)}"
    )
    assert not (contract.expected_buttons - button_codes), (
        f"认证中心缺少按钮权限: {sorted(contract.expected_buttons - button_codes)}"
    )
    assert not (contract.forbidden_buttons & button_codes), (
        f"认证中心返回了不应授权的按钮: {sorted(contract.forbidden_buttons & button_codes)}"
    )
    assert not (contract.expected_apis - api_codes), (
        f"认证中心缺少接口权限: {sorted(contract.expected_apis - api_codes)}"
    )
    assert not (contract.forbidden_apis & api_codes), (
        f"认证中心返回了不应授权的接口: {sorted(contract.forbidden_apis & api_codes)}"
    )
    assert project_menu_ids
    assert project_button_menu_ids <= project_menu_ids
    assert scene_menu_ids
    assert scene_button_menu_ids <= scene_menu_ids


@pytest.mark.parametrize(
    "contract",
    ROLE_CONTRACTS,
    ids=[item.role_code for item in ROLE_CONTRACTS],
)
def test_unified_auth_real_oauth_permission_contract(
    contract: PermissionContract,
) -> None:
    snapshot = _oauth_session(contract.role_code)

    _assert_information_permissions(snapshot, contract)
