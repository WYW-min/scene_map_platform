from __future__ import annotations

import pytest

from app.adapters.auth import get_auth_provider
from app.core.config import settings


@pytest.fixture(autouse=True)
def default_mock_auth_provider(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    if "external" in request.node.path.parts:
        yield
        return

    monkeypatch.setattr(settings, "scene_map_auth_provider", "mock")
    monkeypatch.setattr(settings, "scene_map_datasource_provider", "static")
    get_auth_provider.cache_clear()
    yield
    get_auth_provider.cache_clear()
