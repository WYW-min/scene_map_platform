from __future__ import annotations

from app.adapters.auth.resource_catalog import API_RESOURCES as AUTH_API_RESOURCES

API_RESOURCES: list[dict[str, str]] = list(AUTH_API_RESOURCES.values())
