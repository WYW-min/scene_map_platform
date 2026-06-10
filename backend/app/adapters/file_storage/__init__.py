from __future__ import annotations

from functools import lru_cache

from app.adapters.file_storage.base import FileStorageProvider, StoredObject
from app.adapters.file_storage.implements.local import LocalFileStorageProvider
from app.adapters.file_storage.implements.oss import OssFileStorageProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError


@lru_cache
def get_file_storage_provider(provider_name: str | None = None) -> FileStorageProvider:
    provider_name = (provider_name or settings.file_storage_provider).strip().lower()
    if provider_name == "local":
        provider = LocalFileStorageProvider()
        provider.prepare_storage()
        return provider
    if provider_name == "oss":
        return OssFileStorageProvider()
    raise SceneMapError("CONFIG_ERROR", f"未知文件存储适配器：{settings.file_storage_provider}")


__all__ = [
    "FileStorageProvider",
    "LocalFileStorageProvider",
    "OssFileStorageProvider",
    "StoredObject",
    "get_file_storage_provider",
]
