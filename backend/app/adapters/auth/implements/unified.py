from __future__ import annotations

from time import perf_counter
from typing import Any
from urllib.parse import urlencode

import httpx

from app.adapters.auth.base import AuthLoginResult, AuthProvider
from app.adapters.auth.normalizer import (
    normalize_application_user_resources,
    unwrap_iam_response,
)
from app.adapters.interfaces import ExternalDependencyProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.health.result import DependencyHealthResult
from app.core.logging import logger
from app.core.session_store import SessionSnapshot


AuthHealthStatus = DependencyHealthResult


class UnifiedAuthProvider(AuthProvider, ExternalDependencyProvider):
    """精臣认证中心 OAuth 与权限接口适配器。"""

    provider_name = "unified"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client

    @property
    def base_url(self) -> str:
        return settings.auth_base_url.rstrip("/")

    def list_login_options(self) -> list:
        return []

    def begin_login(
        self,
        *,
        role_code: str | None,
        state: str,
        redirect_uri: str,
    ) -> AuthLoginResult:
        self._require_client_credentials()
        params = urlencode(
            {
                "client_id": settings.scene_map_auth_client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "state": state,
                "scope": "openid profile",
            }
        )
        return AuthLoginResult(redirect_url=f"{self.base_url}/login/oauth/authorize?{params}")

    def complete_login(self, *, code: str, state: str | None, redirect_uri: str) -> SessionSnapshot:
        token_data = self._exchange_authorization_code(code)
        return self._build_session_from_token(token_data)

    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        if not snapshot.refresh_token:
            raise SceneMapError(
                "AUTH_REFRESH_FAILED", "当前会话缺少 refresh_token", status_code=401
            )
        token_data = self._refresh_token(snapshot.refresh_token)
        return self._build_session_from_token(token_data)

    def logout(self, snapshot: SessionSnapshot | None) -> None:
        if snapshot is None or not snapshot.access_token:
            return
        self._require_client_credentials()
        try:
            self._request(
                "POST",
                "/api/oauth/revoke",
                json={
                    "token": snapshot.access_token,
                    "client_id": settings.scene_map_auth_client_id,
                    "client_secret": settings.scene_map_auth_client_secret,
                },
            )
        except SceneMapError as exc:
            logger.bind(
                component="auth",
                action="revoke_token",
                provider=self.provider_name,
                error_code=exc.code,
            ).warning("认证中心令牌撤销失败：{}", exc.message)

    def health_check(self, timeout_seconds: float | None = None) -> AuthHealthStatus:
        started_at = perf_counter()
        try:
            kwargs = {}
            if timeout_seconds is not None:
                kwargs["timeout"] = timeout_seconds
            payload = self._request("GET", "/.well-known/openid-configuration", **kwargs)
        except SceneMapError as exc:
            return AuthHealthStatus(
                name=self.adapter_type,
                provider=self.provider_name,
                status="unhealthy",
                latency_ms=(perf_counter() - started_at) * 1000,
                message="统一认证中心连接检查失败。",
                details={"base_url": self.base_url, "error": exc.message},
            )
        return AuthHealthStatus(
            name=self.adapter_type,
            provider=self.provider_name,
            status="healthy",
            latency_ms=(perf_counter() - started_at) * 1000,
            message="统一认证中心连接检查通过。",
            details={
                "base_url": self.base_url,
                "authorization_endpoint": payload.get("authorization_endpoint"),
                "token_endpoint": payload.get("token_endpoint"),
            },
        )

    def list_application_users(self, snapshot: SessionSnapshot) -> list[dict]:
        payload = self._auth_get(
            "/api/v1/application/user", {"access_token": snapshot.access_token}
        )
        data = unwrap_iam_response(payload, endpoint="/api/v1/application/user")
        return normalize_application_user_resources(data, provider=self.provider_name)

    def _build_session_from_token(self, token_data: dict) -> SessionSnapshot:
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
        self._require_client_credentials()
        payload = self._request(
            "POST",
            "/api/login/oauth/access_token",
            json={
                "grant_type": "authorization_code",
                "client_id": settings.scene_map_auth_client_id,
                "client_secret": settings.scene_map_auth_client_secret,
                "code": code,
            },
        )
        return self._token_payload(payload, action="登录")

    def _refresh_token(self, refresh_token: str) -> dict:
        self._require_client_credentials()
        payload = self._request(
            "POST",
            "/api/login/oauth/refresh_token",
            json={
                "client_id": settings.scene_map_auth_client_id,
                "client_secret": settings.scene_map_auth_client_secret,
                "refresh_token": refresh_token,
            },
        )
        return self._token_payload(payload, action="刷新")

    def _fetch_userinfo(self, token_data: dict) -> dict:
        payload = self._auth_get("/api/v1/userinfo", token_data)
        data = unwrap_iam_response(payload, endpoint="/api/v1/userinfo")
        return data if isinstance(data, dict) else {}

    def _fetch_user_roles(self, token_data: dict) -> list[dict]:
        payload = self._auth_get("/api/v1/user/role", token_data)
        data = unwrap_iam_response(payload, endpoint="/api/v1/user/role")
        return data if isinstance(data, list) else []

    def _fetch_user_menus(self, token_data: dict) -> list[dict]:
        payload = self._auth_get("/api/v1/user/menu", token_data)
        data = unwrap_iam_response(payload, endpoint="/api/v1/user/menu")
        return data if isinstance(data, list) else []

    def _fetch_user_buttons(self, token_data: dict) -> list[dict]:
        payload = self._auth_get("/api/v1/user/button", token_data)
        data = unwrap_iam_response(payload, endpoint="/api/v1/user/button")
        return data if isinstance(data, list) else []

    def _fetch_user_apis(self, token_data: dict) -> dict | list[dict]:
        payload = self._auth_get("/api/v1/user/api", token_data)
        data = unwrap_iam_response(payload, endpoint="/api/v1/user/api")
        return data if isinstance(data, (dict, list)) else []

    def _auth_get(self, path: str, token_data: dict) -> Any:
        access_token = token_data.get("access_token")
        if not access_token:
            raise SceneMapError("AUTH_LOGIN_FAILED", "认证中心未返回 access_token", status_code=502)
        return self._request(
            "GET",
            path,
            headers={"Authorization": f"Bearer {access_token}"},
        )

    def _request(self, method: str, path: str, **kwargs) -> Any:
        started_at = perf_counter()
        try:
            response = self._send(method, path, **kwargs)
            response.raise_for_status()
            payload = response.json()
            logger.bind(
                component="auth",
                action="auth_center_request",
                provider=self.provider_name,
                method=method,
                path=path,
                status_code=response.status_code,
                duration_ms=round((perf_counter() - started_at) * 1000, 2),
                result="success",
            ).debug("认证中心调用完成")
            return payload
        except httpx.HTTPStatusError as exc:
            logger.bind(
                component="auth",
                action="auth_center_request",
                provider=self.provider_name,
                method=method,
                path=path,
                status_code=exc.response.status_code,
                duration_ms=round((perf_counter() - started_at) * 1000, 2),
                result="failed",
                error_code="AUTH_CENTER_HTTP_ERROR",
            ).warning("认证中心 HTTP 调用失败")
            raise SceneMapError(
                "AUTH_CENTER_HTTP_ERROR",
                f"认证中心 HTTP 调用失败：{exc.response.status_code}",
                status_code=502,
            ) from exc
        except httpx.RequestError as exc:
            logger.bind(
                component="auth",
                action="auth_center_request",
                provider=self.provider_name,
                method=method,
                path=path,
                duration_ms=round((perf_counter() - started_at) * 1000, 2),
                result="failed",
                error_code="AUTH_CENTER_NETWORK_ERROR",
                exception_type=type(exc).__name__,
            ).warning("认证中心网络调用失败")
            raise SceneMapError(
                "AUTH_CENTER_NETWORK_ERROR",
                f"认证中心网络调用失败：{exc}",
                status_code=502,
            ) from exc
        except ValueError as exc:
            logger.bind(
                component="auth",
                action="auth_center_request",
                provider=self.provider_name,
                method=method,
                path=path,
                duration_ms=round((perf_counter() - started_at) * 1000, 2),
                result="failed",
                error_code="AUTH_CENTER_INVALID_RESPONSE",
                exception_type=type(exc).__name__,
            ).warning("认证中心返回格式异常")
            raise SceneMapError(
                "AUTH_CENTER_INVALID_RESPONSE",
                "认证中心返回了非 JSON 响应",
                status_code=502,
            ) from exc

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        if self._client is not None:
            return self._client.request(method, path, **kwargs)
        with httpx.Client(
            base_url=self.base_url,
            timeout=settings.auth_http_timeout_seconds,
            trust_env=False,
        ) as client:
            return client.request(method, path, **kwargs)

    def _token_payload(self, payload: Any, *, action: str) -> dict:
        if not isinstance(payload, dict) or not payload.get("access_token"):
            raise SceneMapError(
                "AUTH_LOGIN_FAILED",
                f"认证中心{action}响应缺少 access_token",
                status_code=502,
            )
        return payload

    def _require_client_credentials(self) -> None:
        if settings.scene_map_auth_client_id and settings.scene_map_auth_client_secret:
            return
        raise SceneMapError(
            "CONFIG_ERROR",
            "统一认证中心 ClientID/ClientSecret 未配置",
            status_code=500,
        )
