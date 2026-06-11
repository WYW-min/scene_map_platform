from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import oss2
from oss2 import exceptions as oss_exceptions

from app.adapters.file_storage.base import (
    FileStorageProvider,
    StoredObject,
    join_object_key_prefix,
    normalize_object_key,
    normalize_object_prefix,
)
from app.adapters.interfaces import ExternalDependencyProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.health.result import DependencyHealthResult


@dataclass(frozen=True)
class OssRoot:
    bucket: str
    key_prefix: str = ""


class OssFileStorageProvider(FileStorageProvider, ExternalDependencyProvider):
    provider_name = "oss"

    def __init__(
        self,
        *,
        root: str | None = None,
        endpoint: str | None = None,
        access_key_id: str | None = None,
        access_key_secret: str | None = None,
        connect_timeout_seconds: float | None = None,
        bucket_client: Any | None = None,
    ) -> None:
        parsed_root = parse_oss_root(root if root is not None else settings.file_storage_oss_root)
        self.bucket_name = parsed_root.bucket
        self.key_prefix = parsed_root.key_prefix
        self.endpoint = _normalize_endpoint(
            endpoint if endpoint is not None else settings.file_storage_oss_endpoint
        )
        self.access_key_id = (
            access_key_id if access_key_id is not None else settings.file_storage_oss_access_key_id
        )
        self.access_key_secret = (
            access_key_secret
            if access_key_secret is not None
            else settings.file_storage_oss_access_key_secret
        )
        self.connect_timeout_seconds = (
            connect_timeout_seconds
            if connect_timeout_seconds is not None
            else settings.file_storage_oss_connect_timeout_seconds
        )
        self._validate_config()
        self._bucket = bucket_client or self._build_bucket_client()
        self._bucket_client_injected = bucket_client is not None

    def put_object(self, object_key: str, data: bytes, *, content_type: str) -> StoredObject:
        normalized_key = normalize_object_key(object_key)
        storage_key = self._storage_key(normalized_key)
        try:
            self._bucket.put_object(storage_key, data, headers={"Content-Type": content_type})
        except Exception as exc:
            raise self._storage_error("文件上传到 OSS 失败", exc) from exc
        return StoredObject(
            object_key=normalized_key,
            content_type=content_type,
            size_bytes=len(data),
        )

    def get_object(self, object_key: str) -> bytes:
        storage_key = self._storage_key(object_key)
        try:
            result = self._bucket.get_object(storage_key)
            return result.read()
        except oss_exceptions.NoSuchKey as exc:
            raise SceneMapError("NOT_FOUND", "文件对象不存在", status_code=404) from exc
        except Exception as exc:
            raise self._storage_error("从 OSS 获取文件失败", exc) from exc

    def delete_object(self, object_key: str) -> None:
        storage_key = self._storage_key(object_key)
        try:
            self._bucket.delete_object(storage_key)
        except oss_exceptions.NoSuchKey:
            return
        except Exception as exc:
            raise self._storage_error("删除 OSS 文件失败", exc) from exc

    def exists(self, object_key: str) -> bool:
        storage_key = self._storage_key(object_key)
        try:
            return bool(self._bucket.object_exists(storage_key))
        except Exception as exc:
            raise self._storage_error("检查 OSS 文件是否存在失败", exc) from exc

    def health_check(self, timeout_seconds: float | None = None) -> DependencyHealthResult:
        started_at = time.perf_counter()
        bucket = self._bucket
        if timeout_seconds is not None and not self._bucket_client_injected:
            bucket = self._build_bucket_client(connect_timeout_seconds=timeout_seconds)
        try:
            bucket.get_bucket_info()
        except Exception as exc:
            return DependencyHealthResult(
                name=self.adapter_type,
                provider=self.provider_name,
                status="unhealthy",
                latency_ms=round((time.perf_counter() - started_at) * 1000, 2),
                message="OSS 文件存储连接检查失败。",
                details={
                    "error_type": type(exc).__name__,
                    "endpoint": self.endpoint,
                    "bucket": self.bucket_name,
                    "key_prefix": self.key_prefix,
                },
            )
        return DependencyHealthResult(
            name=self.adapter_type,
            provider=self.provider_name,
            status="healthy",
            latency_ms=round((time.perf_counter() - started_at) * 1000, 2),
            message="OSS 文件存储连接检查通过。",
            details={
                "endpoint": self.endpoint,
                "bucket": self.bucket_name,
                "key_prefix": self.key_prefix,
            },
        )

    def _build_bucket_client(self, *, connect_timeout_seconds: float | None = None):
        auth = oss2.Auth(self.access_key_id, self.access_key_secret)
        return oss2.Bucket(
            auth,
            self.endpoint,
            self.bucket_name,
            connect_timeout=(
                connect_timeout_seconds
                if connect_timeout_seconds is not None
                else self.connect_timeout_seconds
            ),
        )

    def _storage_key(self, object_key: str) -> str:
        return join_object_key_prefix(self.key_prefix, object_key)

    def _validate_config(self) -> None:
        missing = []
        if not self.endpoint:
            missing.append("file_storage.oss.endpoint")
        if not self.bucket_name:
            missing.append("file_storage.oss.root")
        if not self.access_key_id:
            missing.append("file_storage.oss.access_key_id")
        if not self.access_key_secret:
            missing.append("file_storage.oss.access_key_secret")
        if missing:
            raise SceneMapError(
                "CONFIG_ERROR",
                f"OSS 文件存储配置缺失：{', '.join(missing)}",
                status_code=500,
            )

    def _storage_error(self, message: str, exc: Exception) -> SceneMapError:
        return SceneMapError(
            "FILE_STORAGE_ERROR",
            message,
            data={
                "provider": self.provider_name,
                "endpoint": self.endpoint,
                "bucket": self.bucket_name,
                "key_prefix": self.key_prefix,
                "error_type": type(exc).__name__,
            },
            status_code=502,
        )


def parse_oss_root(root: str) -> OssRoot:
    raw = str(root or "").strip()
    if raw.startswith("oss://"):
        raw = raw.removeprefix("oss://")
    raw = raw.strip("/")
    if not raw:
        raise SceneMapError("CONFIG_ERROR", "OSS 文件存储 root 不能为空", status_code=500)
    bucket, _, key_prefix = raw.partition("/")
    if not bucket or "\\" in bucket or bucket in {".", ".."}:
        raise SceneMapError("CONFIG_ERROR", "OSS 文件存储 root 格式不正确", status_code=500)
    return OssRoot(bucket=bucket, key_prefix=normalize_object_prefix(key_prefix))


def _normalize_endpoint(endpoint: str) -> str:
    value = str(endpoint or "").strip()
    if not value:
        return ""
    if "://" not in value:
        return f"https://{value}"
    return value
