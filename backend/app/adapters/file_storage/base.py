from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.adapters.base import AdapterProvider
from app.core.exceptions import SceneMapError


@dataclass(frozen=True)
class StoredObject:
    object_key: str
    content_type: str
    size_bytes: int


class FileStorageProvider(AdapterProvider, ABC):
    adapter_type = "file_storage"

    @abstractmethod
    def put_object(self, object_key: str, data: bytes, *, content_type: str) -> StoredObject:
        ...

    @abstractmethod
    def get_object(self, object_key: str) -> bytes:
        ...

    @abstractmethod
    def delete_object(self, object_key: str) -> None:
        ...

    @abstractmethod
    def exists(self, object_key: str) -> bool:
        ...

    def prepare_storage(self) -> None:
        return None


def normalize_object_key(object_key: str) -> str:
    raw = object_key.strip()
    if not raw or raw.startswith("/") or "\\" in raw:
        raise SceneMapError("INVALID_PARAM", "文件对象 key 格式不正确")
    path = PurePosixPath(raw)
    parts = path.parts
    if any(part in {"", ".", ".."} for part in parts):
        raise SceneMapError("INVALID_PARAM", "文件对象 key 格式不正确")
    return "/".join(parts)


def join_object_key_prefix(prefix: str, object_key: str) -> str:
    normalized_key = normalize_object_key(object_key)
    normalized_prefix = normalize_object_prefix(prefix)
    if not normalized_prefix:
        return normalized_key
    return f"{normalized_prefix}/{normalized_key}"


def normalize_object_prefix(prefix: str) -> str:
    raw = str(prefix or "").strip().strip("/")
    if not raw:
        return ""
    if "\\" in raw:
        raise SceneMapError("CONFIG_ERROR", "文件存储 root 前缀格式不正确", status_code=500)
    path = PurePosixPath(raw)
    parts = path.parts
    if any(part in {"", ".", ".."} for part in parts):
        raise SceneMapError("CONFIG_ERROR", "文件存储 root 前缀格式不正确", status_code=500)
    return "/".join(parts)
