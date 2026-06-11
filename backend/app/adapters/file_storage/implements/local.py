from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from app.adapters.file_storage.base import FileStorageProvider, StoredObject, normalize_object_key
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.core.logging import logger


class LocalFileStorageProvider(FileStorageProvider):
    provider_name = "local"

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or settings.file_storage_local_root_path

    def prepare_storage(self) -> None:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            probe = self.root / f".write-check-{uuid4().hex}"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except OSError as exc:
            raise SceneMapError(
                "CONFIG_ERROR",
                f"文件存储目录不可写，请检查挂载路径与目录权限：{self.root}",
                status_code=500,
            ) from exc
        if _is_container_runtime():
            logger.bind(
                component="file_storage",
                provider=self.provider_name,
                root=str(self.root),
            ).warning(
                "文件存储当前使用 local 适配器，且检测到服务运行在容器环境中；"
                "请确认 file_storage.local.root={} 已挂载到持久化卷。"
                "否则容器重建后上传文件可能丢失，多副本部署可能出现文件读取不一致。",
                self.root,
            )

    def put_object(self, object_key: str, data: bytes, *, content_type: str) -> StoredObject:
        normalized_key = normalize_object_key(object_key)
        target = self._object_path(normalized_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return StoredObject(
            object_key=normalized_key,
            content_type=content_type,
            size_bytes=len(data),
        )

    def get_object(self, object_key: str) -> bytes:
        path = self._object_path(normalize_object_key(object_key))
        try:
            return path.read_bytes()
        except FileNotFoundError as exc:
            raise SceneMapError("NOT_FOUND", "文件对象不存在", status_code=404) from exc

    def delete_object(self, object_key: str) -> None:
        self._object_path(normalize_object_key(object_key)).unlink(missing_ok=True)

    def exists(self, object_key: str) -> bool:
        return self._object_path(normalize_object_key(object_key)).is_file()

    def _object_path(self, object_key: str) -> Path:
        return self.root / object_key


def _is_container_runtime() -> bool:
    if Path("/.dockerenv").exists():
        return True
    if os.getenv("KUBERNETES_SERVICE_HOST"):
        return True
    try:
        cgroup = Path("/proc/1/cgroup").read_text(encoding="utf-8")
    except OSError:
        return False
    markers = ("docker", "kubepods", "containerd")
    return any(marker in cgroup for marker in markers)
