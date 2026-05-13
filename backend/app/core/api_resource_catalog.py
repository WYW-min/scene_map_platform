from __future__ import annotations

from app.adapters.auth.implements.mock import API_RESOURCES as MOCK_API_RESOURCES

API_RESOURCES: list[dict[str, str]] = list(MOCK_API_RESOURCES.values())
