from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import httpx
import pytest
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.adapters.auth.permission_matrix import (
    MODULE_PERMISSION_SPECS,
    ROLE_PERMISSION_CONTRACTS,
    PermissionContract,
    ModulePermissionSpec,
    menu_codes_for_keys,
    module_api_codes,
    module_button_codes,
)
from app.adapters.auth.implements.unified import UnifiedAuthProvider
from app.adapters.auth.resource_catalog import MENU_RESOURCES
from app.core.config import settings
from app.core.session_store import SessionSnapshot

pytestmark = pytest.mark.skipif(
    os.getenv("SCENE_MAP_RUN_EXTERNAL_TESTS") != "1",
    reason="external auth center tests are opt-in",
)


IAM_PASSWORD_AES_KEY = b"vWPkwWNCgcYzmTtFyTywQEDzxeorRLep"
OAUTH_SCOPE = "openid profile"


@dataclass(frozen=True)
class AuthTestAccount:
    role_code: str
    username: str
    password: str


def _setting_or_env(name: str) -> str:
    return os.getenv(name) or str(getattr(settings, name.lower(), "") or "")


def _required_setting(name: str) -> str:
    value = _setting_or_env(name)
    if value:
        return value
    pytest.skip(f"{name} is not configured")
    raise AssertionError("pytest.skip should stop execution")


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if value:
        return value
    pytest.skip(f"{name} is not configured")
    raise AssertionError("pytest.skip should stop execution")


def _redirect_uri() -> str:
    return f"{settings.public_base_url.rstrip('/')}/api/auth/callback"


def _test_account(role_code: str) -> AuthTestAccount:
    env_prefix = f"SCENE_MAP_AUTH_TEST_{role_code.upper()}"
    return AuthTestAccount(
        role_code=role_code,
        username=_required_env(f"{env_prefix}_USERNAME"),
        password=_required_env(f"{env_prefix}_PASSWORD"),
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
        pytest.fail("认证中心应用禁止使用账号密码登录，请在应用配置中开启账号密码登录后重跑。")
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


@lru_cache(maxsize=None)
def _oauth_session(role_code: str) -> SessionSnapshot:
    _required_setting("SCENE_MAP_AUTH_CLIENT_SECRET")
    code, redirect_uri = _request_authorization_code(_test_account(role_code))
    return UnifiedAuthProvider().complete_login(code=code, state=None, redirect_uri=redirect_uri)


def _resource_codes(items: list[dict]) -> set[str]:
    return {str(item.get("code")) for item in items if item.get("code")}


def _assert_module_permissions(
    snapshot: SessionSnapshot,
    contract: PermissionContract,
    module_spec: ModulePermissionSpec,
) -> None:
    menu_codes = _resource_codes(snapshot.menus)
    button_codes = _resource_codes(snapshot.buttons)
    api_codes = _resource_codes(snapshot.apis)
    role_codes = _resource_codes(snapshot.roles)
    required_menu_codes = menu_codes_for_keys(module_spec.required_menu_keys)
    module_menu_code = MENU_RESOURCES[module_spec.menu_key]["code"]
    module_button_codes_value = module_button_codes(module_spec)
    module_api_codes_value = module_api_codes(module_spec)
    menu_ids = {item.get("id") for item in snapshot.menus if item.get("code") == module_menu_code}
    button_menu_ids = {
        item.get("application_menu_id")
        for item in snapshot.buttons
        if str(item.get("code") or "") in module_button_codes_value
    }
    expected_buttons = module_button_codes_value & contract.expected_buttons
    expected_apis = module_api_codes_value & contract.expected_apis
    forbidden_buttons = module_button_codes_value & contract.forbidden_buttons
    forbidden_apis = module_api_codes_value & contract.forbidden_apis

    assert snapshot.user
    assert contract.role_code in role_codes, (
        f"认证中心角色未归一化为内部角色编码 {contract.role_code!r}: {sorted(role_codes)}"
    )
    assert not (required_menu_codes - menu_codes), (
        f"认证中心缺少菜单权限: {sorted(required_menu_codes - menu_codes)}"
    )
    assert not (expected_buttons - button_codes), (
        f"认证中心缺少按钮权限: {sorted(expected_buttons - button_codes)}"
    )
    assert not (forbidden_buttons & button_codes), (
        f"认证中心返回了不应授权的按钮: {sorted(forbidden_buttons & button_codes)}"
    )
    assert not (expected_apis - api_codes), (
        f"认证中心缺少接口权限: {sorted(expected_apis - api_codes)}"
    )
    assert not (forbidden_apis & api_codes), (
        f"认证中心返回了不应授权的接口: {sorted(forbidden_apis & api_codes)}"
    )
    assert menu_ids
    assert button_menu_ids <= menu_ids


@pytest.mark.parametrize(
    "contract",
    ROLE_PERMISSION_CONTRACTS,
    ids=[item.role_code for item in ROLE_PERMISSION_CONTRACTS],
)
@pytest.mark.parametrize(
    "module_spec",
    MODULE_PERMISSION_SPECS,
    ids=[item.module_code for item in MODULE_PERMISSION_SPECS],
)
def test_unified_auth_real_oauth_permission_contract(
    contract: PermissionContract,
    module_spec: ModulePermissionSpec,
) -> None:
    snapshot = _oauth_session(contract.role_code)

    _assert_module_permissions(snapshot, contract, module_spec)
