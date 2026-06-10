from __future__ import annotations

from collections.abc import Iterable

from app.adapters.base import AdapterProvider
from app.adapters.auth import get_auth_provider
from app.adapters.config import get_config_provider
from app.adapters.database import get_database_provider
from app.adapters.datasource import iter_data_source_providers
from app.adapters.file_storage import get_file_storage_provider


def available_adapter_provider_classes() -> dict[str, dict[str, type[AdapterProvider]]]:
    _import_known_adapter_implementations()
    catalog: dict[str, dict[str, type[AdapterProvider]]] = {}
    for provider_class in _iter_adapter_provider_subclasses(AdapterProvider):
        adapter_type = str(getattr(provider_class, "adapter_type", "") or "")
        provider_name = str(provider_class.__dict__.get("provider_name", "") or "")
        if not adapter_type or not provider_name:
            continue
        providers = catalog.setdefault(adapter_type, {})
        if provider_name in providers and providers[provider_name] is not provider_class:
            raise RuntimeError(f"重复的适配器 provider：{adapter_type}({provider_name})")
        providers[provider_name] = provider_class
    return catalog


def iter_active_adapter_providers() -> list[AdapterProvider]:
    return [
        get_database_provider(),
        get_config_provider(),
        *iter_data_source_providers(),
        get_auth_provider(),
        get_file_storage_provider(),
    ]


def _iter_adapter_provider_subclasses(
    provider_class: type[AdapterProvider],
) -> Iterable[type[AdapterProvider]]:
    for subclass in provider_class.__subclasses__():
        yield subclass
        yield from _iter_adapter_provider_subclasses(subclass)


def _import_known_adapter_implementations() -> None:
    import app.adapters.auth.implements.mock  # noqa: F401
    import app.adapters.auth.implements.unified  # noqa: F401
    import app.adapters.config.implements.local  # noqa: F401
    import app.adapters.config.implements.nacos  # noqa: F401
    import app.adapters.database.implements.mysql  # noqa: F401
    import app.adapters.database.implements.sqlite  # noqa: F401
    import app.adapters.datasource.implements.clickhouse  # noqa: F401
    import app.adapters.datasource.implements.static  # noqa: F401
    import app.adapters.file_storage.implements.local  # noqa: F401
    import app.adapters.file_storage.implements.oss  # noqa: F401
