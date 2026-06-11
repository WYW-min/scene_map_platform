from __future__ import annotations

from collections.abc import Sequence

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.session_store import SessionSnapshot, session_store


def current_session_from_request(request: Request) -> SessionSnapshot | None:
    session_id = request.cookies.get(settings.session_cookie_name)
    return session_store.get(session_id)


def require_current_session(request: Request) -> SessionSnapshot:
    snapshot = current_session_from_request(request)
    if snapshot is None or not snapshot.authenticated:
        raise SceneMapError("UNAUTHORIZED", "登录已失效，请重新登录", status_code=401)
    return snapshot


def has_api_permission(snapshot: SessionSnapshot, resource_code: str) -> bool:
    return any(
        item.get("code") == resource_code or item.get("uid") == resource_code
        for item in snapshot.apis
    )


def has_any_api_permission(snapshot: SessionSnapshot, resource_codes: Sequence[str]) -> bool:
    return any(has_api_permission(snapshot, resource_code) for resource_code in resource_codes)


def require_api_permission(resource_code: str):
    def dependency(request: Request) -> SessionSnapshot:
        snapshot = require_current_session(request)
        if not has_api_permission(snapshot, resource_code):
            raise SceneMapError("FORBIDDEN", "无权限访问当前接口", status_code=403)
        return snapshot

    return dependency


def require_any_api_permission(resource_codes: Sequence[str]):
    def dependency(request: Request) -> SessionSnapshot:
        snapshot = require_current_session(request)
        if not has_any_api_permission(snapshot, resource_codes):
            raise SceneMapError("FORBIDDEN", "无权限访问当前接口", status_code=403)
        return snapshot

    return dependency
