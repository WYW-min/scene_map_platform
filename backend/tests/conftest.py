from __future__ import annotations

import pytest

from app.adapters.auth import get_auth_provider
from app.adapters.datasource import get_data_source_provider
from app.core.config import settings


@pytest.fixture(autouse=True)
def default_mock_auth_provider(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    if "external" in request.node.path.parts:
        yield
        return

    monkeypatch.setattr(settings, "scene_map_auth_provider", "mock")
    monkeypatch.setattr(settings, "datasource_default", "static_local")
    monkeypatch.setattr(
        settings,
        "datasource_connections",
        {
            "static_local": {
                "display_name": "本地静态数据源",
                "provider": "static",
                "root": "",
            }
        },
    )
    get_auth_provider.cache_clear()
    get_data_source_provider.cache_clear()
    yield
    get_auth_provider.cache_clear()
    get_data_source_provider.cache_clear()
