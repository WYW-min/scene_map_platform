from __future__ import annotations

from fastapi import APIRouter

from app.routers.v1 import (
    annotation,
    files,
    import_jobs,
    projects,
    scene_categories,
    standard_rules,
)

router = APIRouter()
router.include_router(annotation.router)
router.include_router(files.router)
router.include_router(import_jobs.router)
router.include_router(projects.router)
router.include_router(scene_categories.router)
router.include_router(standard_rules.router)
