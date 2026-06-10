from __future__ import annotations

from app.adapters.registry import available_adapter_provider_classes


def test_adapter_catalog_lists_known_provider_classes() -> None:
    catalog = available_adapter_provider_classes()

    assert set(catalog["config"]) >= {"local", "nacos"}
    assert set(catalog["datasource"]) >= {"static", "clickhouse"}
    assert set(catalog["auth"]) >= {"mock", "unified"}
    assert set(catalog["database"]) >= {"mysql", "sqlite"}
    assert set(catalog["file_storage"]) >= {"local", "oss"}
