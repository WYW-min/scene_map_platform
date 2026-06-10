from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from app.adapters.auth import get_auth_provider
from app.core.config import settings
from app.core.health.dependencies import build_dependency_health_registry
from app.core.permission_guard import current_session_from_request, require_current_session
from app.core.responses import api_response
from app.core.session_store import SessionSnapshot, session_store

router = APIRouter(tags=["auth"])
center_router = APIRouter(tags=["auth"])


def _safe_next(value: str | None) -> str:
    if not value or not value.startswith("/") or value.startswith("//"):
        return "/information"
    return value


def _callback_url(request: Request) -> str:
    return f"{settings.public_base_url}/api/auth/callback"


def _set_session_cookie(response: Response, snapshot: SessionSnapshot) -> None:
    session_id = session_store.create(snapshot)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_id,
        max_age=settings.session_cookie_max_age_seconds,
        httponly=True,
        samesite="lax",
    )


def _session_payload(snapshot: SessionSnapshot | None) -> dict:
    if snapshot is None or not snapshot.authenticated:
        return {"authenticated": False, "session": None}
    return {"authenticated": True, "session": snapshot.to_public_dict()}


@router.get("/login-options")
def login_options() -> dict:
    provider = get_auth_provider()
    return api_response(
        {
            "provider": provider.provider_name,
            "roles": [item.__dict__ for item in provider.list_login_options()],
        }
    )


@router.get("/login")
def login(request: Request, role_code: str | None = None, next: str = "/information"):
    provider = get_auth_provider()
    next_path = _safe_next(next)
    result = provider.begin_login(
        role_code=role_code,
        state=next_path,
        redirect_uri=_callback_url(request),
    )
    if result.session is not None:
        response = RedirectResponse(next_path)
        _set_session_cookie(response, result.session)
        return response
    return RedirectResponse(result.redirect_url or f"/login?next={quote(next_path)}")


@router.get("/callback")
def callback(request: Request, code: str, state: str | None = None):
    provider = get_auth_provider()
    next_path = _safe_next(state)
    snapshot = provider.complete_login(code=code, state=state, redirect_uri=_callback_url(request))
    response = RedirectResponse(next_path)
    _set_session_cookie(response, snapshot)
    return response


@router.post("/refresh")
def refresh(request: Request) -> dict:
    session_id = request.cookies.get(settings.session_cookie_name)
    snapshot = require_current_session(request)
    refreshed = get_auth_provider().refresh_session(snapshot)
    if session_id:
        session_store.update(session_id, refreshed)
    return api_response(_session_payload(refreshed))


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    session_id = request.cookies.get(settings.session_cookie_name)
    snapshot = current_session_from_request(request)
    get_auth_provider().logout(snapshot)
    session_store.delete(session_id)
    response.delete_cookie(settings.session_cookie_name)
    return api_response({"authenticated": False})


@center_router.get("/auth-center/check")
def auth_center_check() -> dict:
    provider = get_auth_provider()
    results = build_dependency_health_registry().check_all()
    for item in results:
        if item.name == "auth":
            return api_response(item.to_public_dict())
    return api_response(
        {
            "provider": provider.provider_name,
            "status": "not_checked",
            "message": "当前认证适配器未参与外部依赖健康检查。",
        }
    )
