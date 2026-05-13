from __future__ import annotations

from fastapi import APIRouter

from app.core.responses import api_response

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return api_response({"status": "ok"})
