from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.adapters.auth.implements.unified import UnifiedAuthProvider
from app.adapters.auth.normalizer import normalize_api_resource
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot


def _iam(data):
    return {"code": 0, "status": "ok", "msg": "success", "data": data}


def _configure_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_base_url", "https://auth.example.com")
    monkeypatch.setattr(settings, "scene_map_auth_client_id", "scene-map-client")
    monkeypatch.setattr(settings, "scene_map_auth_client_secret", "scene-map-secret")


def _permission_payloads() -> dict[str, object]:
    return {
        "/api/v1/userinfo": _iam(
            {
                "user_id": "user-001",
                "user_uid": "user-001",
                "name": "tester",
                "display_name": "测试用户",
            }
        ),
        "/api/v1/user/role": _iam(
            [
                {
                    "id": 1,
                    "uid": "R001",
                    "name": "运营人员",
                    "application_name": "scene_map_platform_dev",
                    "status": True,
                }
            ]
        ),
        "/api/v1/user/menu": _iam(
            [
                {
                    "id": 100,
                    "uid": "M100",
                    "menu_id": 100,
                    "name": "信息配置",
                    "route": "/information",
                    "parent_id": 0,
                    "status": True,
                },
                {
                    "id": 101,
                    "uid": "M101",
                    "menu_id": 101,
                    "name": "项目信息",
                    "route": "/information/projects",
                    "parent_id": 100,
                    "status": True,
                },
            ]
        ),
        "/api/v1/user/button": _iam(
            [
                {
                    "id": 1000,
                    "uid": "BT1000",
                    "name": "查看项目信息",
                    "code": "button.information.project.view",
                    "description": "查看项目信息",
                    "status": True,
                    "application_menu_id": 101,
                },
                {
                    "id": 1001,
                    "uid": "BT1001",
                    "name": "新增项目",
                    "code": "button.information.project.create",
                    "description": "新增项目",
                    "status": True,
                    "application_menu_id": 101,
                },
            ]
        ),
        "/api/v1/user/api": _iam(
            {
                "application_name": "scene_map_platform_dev",
                "apis": [
                    {"uid": "I001", "method": "get", "route": "/api/v1/projects"},
                    {
                        "uid": "I002",
                        "method": "PATCH",
                        "route": "/api/v1/projects/{project_id}",
                    },
                ],
            }
        ),
    }


def test_unified_auth_begin_login_uses_documented_authorize_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_auth(monkeypatch)

    result = UnifiedAuthProvider().begin_login(
        role_code=None,
        state="/information",
        redirect_uri="http://scene-map.test/api/auth/callback",
    )

    assert result.redirect_url is not None
    parsed = urlparse(result.redirect_url)
    query = parse_qs(parsed.query)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == (
        "https://auth.example.com/login/oauth/authorize"
    )
    assert query["client_id"] == ["scene-map-client"]
    assert query["redirect_uri"] == ["http://scene-map.test/api/auth/callback"]
    assert query["response_type"] == ["code"]
    assert query["state"] == ["/information"]


def test_unified_auth_complete_login_builds_normalized_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_auth(monkeypatch)
    requests: list[httpx.Request] = []
    payloads = _permission_payloads()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/login/oauth/access_token":
            return httpx.Response(
                200,
                json={
                    "access_token": "access-token-001",
                    "refresh_token": "refresh-token-001",
                    "expires_in": 3600,
                },
            )
        if request.url.path in payloads:
            return httpx.Response(200, json=payloads[request.url.path])
        return httpx.Response(404, json={"msg": "not found"})

    client = httpx.Client(
        base_url="https://auth.example.com",
        transport=httpx.MockTransport(handler),
    )

    snapshot = UnifiedAuthProvider(client=client).complete_login(
        code="oauth-code",
        state="/information",
        redirect_uri="http://scene-map.test/api/auth/callback",
    )

    assert snapshot.authenticated is True
    assert snapshot.provider == "unified"
    assert snapshot.user["uid"] == "user-001"
    assert snapshot.access_token == "access-token-001"
    assert {item["code"] for item in snapshot.roles} == {"operator"}
    assert {item["code"] for item in snapshot.menus} == {
        "menu.information",
        "menu.information.projects",
    }
    assert {item["code"] for item in snapshot.buttons} == {
        "button.information.project.view",
        "button.information.project.create",
    }
    assert {item["code"] for item in snapshot.apis} == {
        "api.project.list",
        "api.project.update",
    }
    assert {item["application_menu_id"] for item in snapshot.buttons} == {101}

    protected_requests = [
        item
        for item in requests
        if item.url.path.startswith("/api/v1/user/") or item.url.path == "/api/v1/userinfo"
    ]
    assert protected_requests
    assert all(
        item.headers["authorization"] == "Bearer access-token-001" for item in protected_requests
    )


def test_unified_auth_normalizes_import_validate_route_aliases() -> None:
    assert (
        normalize_api_resource(
            {
                "uid": "I-import-validate",
                "method": "POST",
                "route": "/api/v1/import-jobs/{import_type}/validate",
            }
        )["code"]
        == "api.import_job.validate"
    )
    assert (
        normalize_api_resource(
            {
                "uid": "I-import-validate-job",
                "method": "POST",
                "route": "/api/v1/import-jobs/{import_type}/validate-job",
            }
        )["code"]
        == "api.import_job.validate"
    )


def test_unified_auth_normalizes_shared_route_aliases() -> None:
    assert (
        normalize_api_resource(
            {
                "uid": "I-project-owners",
                "method": "GET",
                "route": "/api/v1/projects/owners",
            }
        )["code"]
        == "api.project.options"
    )
    assert (
        normalize_api_resource(
            {
                "uid": "I-rule-filter-options",
                "method": "GET",
                "route": "/api/v1/rules/filter-options",
            }
        )["code"]
        == "api.rule.list"
    )


def test_unified_auth_refresh_and_logout(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure_auth(monkeypatch)
    requests: list[httpx.Request] = []
    payloads = _permission_payloads()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/login/oauth/access_token":
            return httpx.Response(
                200,
                json={
                    "access_token": "old-access-token",
                    "refresh_token": "old-refresh-token",
                    "expires_in": 3600,
                },
            )
        if request.url.path == "/api/login/oauth/refresh_token":
            return httpx.Response(
                200,
                json={
                    "access_token": "new-access-token",
                    "refresh_token": "new-refresh-token",
                    "expires_in": 3600,
                },
            )
        if request.url.path == "/api/oauth/revoke":
            return httpx.Response(200, json={"code": 0, "status": "ok", "msg": "success"})
        if request.url.path in payloads:
            return httpx.Response(200, json=payloads[request.url.path])
        return httpx.Response(404, json={"msg": "not found"})

    client = httpx.Client(
        base_url="https://auth.example.com",
        transport=httpx.MockTransport(handler),
    )
    provider = UnifiedAuthProvider(client=client)
    snapshot = provider.complete_login(code="oauth-code", state=None, redirect_uri="")
    refreshed = provider.refresh_session(snapshot)
    provider.logout(refreshed)

    assert refreshed.access_token == "new-access-token"
    assert refreshed.refresh_token == "new-refresh-token"
    assert any(item.url.path == "/api/login/oauth/refresh_token" for item in requests)
    assert any(item.url.path == "/api/oauth/revoke" for item in requests)


def test_unified_auth_health_check_uses_oidc_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure_auth(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/.well-known/openid-configuration"
        return httpx.Response(
            200,
            json={
                "authorization_endpoint": "https://auth.example.com/login/oauth/authorize",
                "token_endpoint": "https://auth.example.com/api/login/oauth/access_token",
            },
        )

    client = httpx.Client(
        base_url="https://auth.example.com",
        transport=httpx.MockTransport(handler),
    )

    health = UnifiedAuthProvider(client=client).health_check()

    assert health.status == "healthy"
    assert health.detail["token_endpoint"].endswith("/api/login/oauth/access_token")


def test_unified_auth_lists_application_users(monkeypatch: pytest.MonkeyPatch) -> None:
    _configure_auth(monkeypatch)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/application/user":
            return httpx.Response(
                200,
                json=_iam(
                    [
                        {
                            "id": 1,
                            "uid": "user-001",
                            "name": "tester",
                            "display_name": "测试用户",
                            "title": "运营人员",
                            "department_name": ["数据团队", "场景地图"],
                            "email": "tester@example.com",
                        }
                    ]
                ),
            )
        return httpx.Response(404, json={"msg": "not found"})

    client = httpx.Client(
        base_url="https://auth.example.com",
        transport=httpx.MockTransport(handler),
    )

    users = UnifiedAuthProvider(client=client).list_application_users(
        SessionSnapshot(authenticated=True, access_token="access-token-001")
    )

    assert users == [
        {
            "provider": "unified",
            "external_uid": "user-001",
            "username": "tester",
            "display_name": "测试用户",
            "title": "运营人员",
            "department_name": ["数据团队", "场景地图"],
            "avatar": "",
            "email": "tester@example.com",
            "phone": "",
            "dingtalk_id": "",
            "beisen_user_id": "",
            "beisen_job_number": "",
        }
    ]
    assert requests[0].headers["authorization"] == "Bearer access-token-001"


def test_unified_auth_rejects_failed_iam_wrapped_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_auth(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/login/oauth/access_token":
            return httpx.Response(
                200,
                json={
                    "access_token": "access-token-001",
                    "refresh_token": "refresh-token-001",
                    "expires_in": 3600,
                },
            )
        if request.url.path == "/api/v1/userinfo":
            return httpx.Response(200, json={"code": 50001, "status": "fail", "msg": "bad"})
        return httpx.Response(200, json=_iam([]))

    client = httpx.Client(
        base_url="https://auth.example.com",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(SceneMapError) as exc:
        UnifiedAuthProvider(client=client).complete_login(
            code="oauth-code",
            state=None,
            redirect_uri="",
        )

    assert exc.value.code == "AUTH_CENTER_ERROR"
