from __future__ import annotations

from fastapi import APIRouter

from app.routers.v1 import projects, scene_categories

router = APIRouter()
router.include_router(projects.router)
router.include_router(scene_categories.router)
