from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.adapters.auth import get_auth_provider
from app.core.datasource_health import run_datasource_health_check_once
from app.core.responses import api_response
from app.db import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return api_response({"status": "ok"})


@router.get("/health/dependencies")
async def dependency_health_check() -> dict:
    mysql = _mysql_health()
    datasource = await run_datasource_health_check_once()
    auth = get_auth_provider().health_check()
    items = {
        "mysql": mysql,
        "datasource": {
            "provider": datasource.provider,
            "status": datasource.status,
            "latency_ms": datasource.latency_ms,
            "message": datasource.message,
            "details": datasource.details,
        },
        "auth_center": {
            "provider": auth.provider,
            "status": auth.status,
            "latency_ms": auth.latency_ms,
            "detail": auth.detail,
        },
    }
    overall = "healthy" if all(item["status"] == "healthy" for item in items.values()) else "unhealthy"
    return api_response({"status": overall, "items": items})


def _mysql_health() -> dict:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - defensive dependency boundary
        return {
            "provider": "mysql",
            "status": "unhealthy",
            "latency_ms": 0.0,
            "message": "MySQL ping failed.",
            "details": {"error_type": type(exc).__name__},
        }
    return {
        "provider": "mysql",
        "status": "healthy",
        "latency_ms": 0.0,
        "message": "MySQL ping succeeded.",
        "details": {},
    }
