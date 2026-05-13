from __future__ import annotations

from functools import lru_cache

from app.adapters.auth.base import AuthProvider
from app.adapters.auth.implements.mock import MockAuthProvider
from app.adapters.auth.implements.unified import UnifiedAuthProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError


@lru_cache
def get_auth_provider() -> AuthProvider:
    provider = settings.scene_map_auth_provider.strip().lower()
    if provider in {"mock", "dev"}:
        return MockAuthProvider()
    if provider in {"unified", "iam"}:
        return UnifiedAuthProvider()
    raise SceneMapError("CONFIG_ERROR", f"未知认证适配器：{settings.scene_map_auth_provider}")


__all__ = ["AuthProvider", "get_auth_provider"]
