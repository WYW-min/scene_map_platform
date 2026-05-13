from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.permission_guard import current_session_from_request
from app.core.responses import api_response

router = APIRouter(tags=["session"])


@router.get("/session")
def current_session(request: Request) -> dict:
    snapshot = current_session_from_request(request)
    if snapshot is None:
        return api_response({"authenticated": False, "session": None})
    return api_response({"authenticated": True, "session": snapshot.to_public_dict()})
