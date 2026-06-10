from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.exceptions import SceneMapError
from app.domains.enums import FileAssetStatus
from app.services import file_assets as file_assets_module
from app.services.file_assets import FileAssetService


class FakeRepo:
    def __init__(self, asset) -> None:
        self.asset = asset

    def get_by_code(self, file_code: str):
        return self.asset


class FakeStorage:
    provider_name = "oss"

    def __init__(self) -> None:
        self.read_keys: list[str] = []

    def get_object(self, object_key: str) -> bytes:
        self.read_keys.append(object_key)
        return b"image-bytes"


def test_file_asset_service_reads_content_with_current_storage_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asset = SimpleNamespace(
        file_code="FILE-001",
        status=FileAssetStatus.ACTIVE.value,
        storage_provider="oss",
        object_key="scene-category/2026/06/09/a.png",
        content_type="image/png",
        asset_scope="scene_category_image",
    )
    storage = FakeStorage()
    monkeypatch.setattr(
        file_assets_module,
        "get_file_storage_provider",
        lambda: storage,
    )
    service = FileAssetService(db=None)
    service.repo = FakeRepo(asset)

    content, content_type = service.get_content("FILE-001")

    assert storage.read_keys == ["scene-category/2026/06/09/a.png"]
    assert content == b"image-bytes"
    assert content_type == "image/png"


def test_file_asset_service_reports_inaccessible_storage_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asset = SimpleNamespace(
        file_code="FILE-001",
        status=FileAssetStatus.ACTIVE.value,
        storage_provider="local",
        object_key="scene-category/missing.png",
        content_type="image/png",
        asset_scope="scene_category_image",
    )

    class MissingStorage:
        provider_name = "oss"

        def get_object(self, object_key: str) -> bytes:
            raise SceneMapError("NOT_FOUND", "文件对象不存在", status_code=404)

    monkeypatch.setattr(
        file_assets_module,
        "get_file_storage_provider",
        lambda: MissingStorage(),
    )
    service = FileAssetService(db=None)
    service.repo = FakeRepo(asset)

    with pytest.raises(SceneMapError) as exc_info:
        service.get_content("FILE-001")

    assert exc_info.value.code == "FILE_NOT_ACCESSIBLE"
    assert exc_info.value.status_code == 404
