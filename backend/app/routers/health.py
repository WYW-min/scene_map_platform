from __future__ import annotations

from fastapi import APIRouter

from app.core.health.dependencies import (
    build_dependency_health_registry,
    log_runtime_dependency_health_results,
)
from app.core.responses import api_response

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return api_response({"status": "ok"})


@router.get("/health/dependencies")
def dependency_health_check() -> dict:
    results = build_dependency_health_registry().check_all()
    log_runtime_dependency_health_results(results)
    items = {item.name: item.to_public_dict() for item in results}
    overall = "healthy" if all(item.healthy for item in results) else "unhealthy"
    return api_response({"status": overall, "items": items})
