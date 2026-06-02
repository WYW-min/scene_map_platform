from __future__ import annotations

from fastapi import Request

from app.core.exceptions import SceneMapError
from app.core.request_context import current_request_id
from app.core.session_store import SessionSnapshot
from app.services.platform.audit_logs import AuditRequestContext
from app.services.project import ProjectActor


def actor_from_session(snapshot: SessionSnapshot) -> ProjectActor:
    user = snapshot.user
    user_id = str(
        user.get("uid")
        or user.get("user_uid")
        or user.get("user_id")
        or user.get("id")
        or ""
    ).strip()
    display_name = str(
        user.get("display_name")
        or user.get("real_name")
        or user.get("name")
        or user_id
    ).strip()
    if not user_id or not display_name:
        raise SceneMapError("AUTH_USER_MISSING", "当前登录用户信息不完整", status_code=401)
    role_codes = tuple(
        str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
        for item in snapshot.roles
        if str(item.get("code") or item.get("uid") or item.get("name") or "").strip()
    )
    return ProjectActor(user_id=user_id, display_name=display_name[:80], role_codes=role_codes)


def audit_context_from_request(request: Request) -> AuditRequestContext:
    forwarded_for = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    client_ip = forwarded_for
    if not client_ip and request.client is not None:
        client_ip = request.client.host
    return AuditRequestContext(
        request_id=current_request_id(),
        client_ip=client_ip,
        user_agent=request.headers.get("user-agent", ""),
    )
