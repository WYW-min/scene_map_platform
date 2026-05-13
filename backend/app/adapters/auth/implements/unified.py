from __future__ import annotations

from urllib.parse import urlencode

from app.adapters.auth.base import AuthHealthStatus, AuthLoginResult
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot


class UnifiedAuthProvider:
    """Adapter shell for the company IAM OAuth integration."""

    provider_name = "unified"

    def list_login_options(self) -> list:
        return []

    def begin_login(
        self,
        *,
        role_code: str | None,
        state: str,
        redirect_uri: str,
    ) -> AuthLoginResult:
        params = urlencode(
            {
                "client_id": settings.scene_map_auth_client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "state": state,
                "scope": "openid profile",
            }
        )
        return AuthLoginResult(
            redirect_url=f"{settings.auth_base_url.rstrip('/')}/api/login/oauth/authorize?{params}"
        )

    def complete_login(self, *, code: str, state: str | None, redirect_uri: str) -> SessionSnapshot:
        raise SceneMapError(
            "AUTH_PROVIDER_NOT_READY",
            "统一认证中心适配器尚未接入真实 Token 和权限拉取逻辑",
            status_code=501,
        )

    def refresh_session(self, snapshot: SessionSnapshot) -> SessionSnapshot:
        raise SceneMapError(
            "AUTH_PROVIDER_NOT_READY",
            "统一认证中心刷新逻辑尚未接入",
            status_code=501,
        )

    def logout(self, snapshot: SessionSnapshot | None) -> None:
        return None

    def health_check(self) -> AuthHealthStatus:
        return AuthHealthStatus(
            provider=self.provider_name,
            status="unknown",
            latency_ms=0.0,
            detail={"base_url": settings.auth_base_url},
        )
