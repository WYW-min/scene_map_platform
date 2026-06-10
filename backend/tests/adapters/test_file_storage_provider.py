from __future__ import annotations

from pathlib import Path

import pytest

from app.adapters.file_storage import (
    LocalFileStorageProvider,
    OssFileStorageProvider,
    get_file_storage_provider,
)
from app.adapters.file_storage.implements.oss import parse_oss_root
from app.core.config import settings
from app.core.exceptions import SceneMapError


class FakeOssObject:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def read(self) -> bytes:
        return self.data


class FakeOssBucket:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, dict]] = {}
        self.info_checked = False

    def put_object(self, key: str, data: bytes, headers=None) -> None:
        self.objects[key] = (data, headers or {})

    def get_object(self, key: str) -> FakeOssObject:
        if key not in self.objects:
            from oss2 import exceptions as oss_exceptions

            raise oss_exceptions.NoSuchKey(404, {}, "", {})
        return FakeOssObject(self.objects[key][0])

    def delete_object(self, key: str) -> None:
        self.objects.pop(key, None)

    def object_exists(self, key: str) -> bool:
        return key in self.objects

    def get_bucket_info(self) -> object:
        self.info_checked = True
        return object()


def test_local_file_storage_put_get_delete(tmp_path: Path) -> None:
    provider = LocalFileStorageProvider(root=tmp_path)
    provider.prepare_storage()

    stored = provider.put_object(
        "scene-category/2026/06/08/a.png",
        b"image-bytes",
        content_type="image/png",
    )

    assert stored.object_key == "scene-category/2026/06/08/a.png"
    assert stored.size_bytes == len(b"image-bytes")
    assert provider.exists(stored.object_key)
    assert provider.get_object(stored.object_key) == b"image-bytes"

    provider.delete_object(stored.object_key)

    assert not provider.exists(stored.object_key)


@pytest.mark.parametrize("object_key", ["", "/a.png", "../a.png", "a\\b.png"])
def test_local_file_storage_rejects_unsafe_object_key(
    tmp_path: Path,
    object_key: str,
) -> None:
    provider = LocalFileStorageProvider(root=tmp_path)

    with pytest.raises(SceneMapError):
        provider.put_object(object_key, b"x", content_type="image/png")


def test_file_storage_factory_uses_local_provider(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "file_storage_provider", "local")
    monkeypatch.setattr(settings, "file_storage_local_root", str(tmp_path))
    get_file_storage_provider.cache_clear()

    provider = get_file_storage_provider()

    assert isinstance(provider, LocalFileStorageProvider)
    assert tmp_path.exists()
    get_file_storage_provider.cache_clear()


def test_oss_root_parses_bucket_and_prefix() -> None:
    root = parse_oss_root("oss://scene-map-nonprod/fat")

    assert root.bucket == "scene-map-nonprod"
    assert root.key_prefix == "fat"


def test_oss_file_storage_put_get_delete_with_relative_object_key() -> None:
    bucket = FakeOssBucket()
    provider = OssFileStorageProvider(
        root="scene-map-nonprod/fat",
        endpoint="oss-cn-test.aliyuncs.com",
        access_key_id="ak",
        access_key_secret="sk",
        bucket_client=bucket,
    )

    stored = provider.put_object(
        "scene-category/2026/06/09/a.png",
        b"image-bytes",
        content_type="image/png",
    )

    assert stored.object_key == "scene-category/2026/06/09/a.png"
    assert "fat/scene-category/2026/06/09/a.png" in bucket.objects
    assert provider.exists(stored.object_key)
    assert provider.get_object(stored.object_key) == b"image-bytes"

    provider.delete_object(stored.object_key)

    assert not provider.exists(stored.object_key)


def test_oss_file_storage_health_check_uses_bucket_info() -> None:
    bucket = FakeOssBucket()
    provider = OssFileStorageProvider(
        root="scene-map-nonprod/fat",
        endpoint="oss-cn-test.aliyuncs.com",
        access_key_id="ak",
        access_key_secret="sk",
        bucket_client=bucket,
    )

    result = provider.health_check()

    assert result.healthy is True
    assert bucket.info_checked is True
    assert result.details["bucket"] == "scene-map-nonprod"
    assert result.details["key_prefix"] == "fat"


def test_file_storage_factory_uses_oss_provider(monkeypatch) -> None:
    monkeypatch.setattr(settings, "file_storage_provider", "oss")
    monkeypatch.setattr(settings, "file_storage_oss_root", "scene-map-nonprod/fat")
    monkeypatch.setattr(settings, "file_storage_oss_endpoint", "oss-cn-test.aliyuncs.com")
    monkeypatch.setattr(settings, "file_storage_oss_access_key_id", "ak")
    monkeypatch.setattr(settings, "file_storage_oss_access_key_secret", "sk")
    get_file_storage_provider.cache_clear()

    provider = get_file_storage_provider()

    assert isinstance(provider, OssFileStorageProvider)
    assert provider.bucket_name == "scene-map-nonprod"
    assert provider.key_prefix == "fat"

    get_file_storage_provider.cache_clear()


def test_oss_file_storage_rejects_missing_config() -> None:
    with pytest.raises(SceneMapError, match="OSS 文件存储 root 不能为空"):
        OssFileStorageProvider(
            root="",
            endpoint="oss-cn-test.aliyuncs.com",
            access_key_id="ak",
            access_key_secret="sk",
            bucket_client=FakeOssBucket(),
        )
