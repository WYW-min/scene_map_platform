from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.enums import FileAssetStatus
from app.models.files import FileAsset
from app.models.projects import (
    Project,
    SceneCategoryImage,
    SceneCategoryPrimary,
    SceneCategorySecondary,
    SceneCategoryTertiary,
)
from app.models.time import utc_now
from app.services.cleanup import parse_duration_seconds
from app.services.file_asset_cleanup import (
    FileAssetCleanupConfig,
    cleanup_file_assets_once,
)


@pytest.fixture
def cleanup_db() -> Iterator["FileAssetCleanupTestDb"]:
    db = FileAssetCleanupTestDb()
    try:
        yield db
    finally:
        db.dispose()


class FakeStorage:
    provider_name = "local"

    def __init__(self) -> None:
        self.deleted_keys: list[str] = []
        self.failed_keys: set[str] = set()

    def delete_object(self, object_key: str) -> None:
        if object_key in self.failed_keys:
            raise RuntimeError("storage unavailable")
        self.deleted_keys.append(object_key)


class FileAssetCleanupTestDb:
    def __init__(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        for table in (
            Project.__table__,
            SceneCategoryPrimary.__table__,
            SceneCategorySecondary.__table__,
            SceneCategoryTertiary.__table__,
            FileAsset.__table__,
            SceneCategoryImage.__table__,
        ):
            table.create(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        with self.session_factory() as db:
            yield db

    def dispose(self) -> None:
        self.engine.dispose()

    def create_asset(
        self,
        *,
        updated_days_ago: int,
        file_code: str | None = None,
        status: FileAssetStatus = FileAssetStatus.ACTIVE,
        asset_scope: str = "scene_category_image",
    ) -> FileAsset:
        now = utc_now()
        updated_at = now - timedelta(days=updated_days_ago)
        with self.session_factory() as db:
            asset = FileAsset(
                file_code=file_code or f"FILE-test-{uuid4().hex}",
                storage_provider="local",
                object_key=f"scene-category/test/{uuid4().hex}.png",
                original_filename="scene.png",
                content_type="image/png",
                file_size_bytes=12,
                sha256=uuid4().hex + uuid4().hex,
                asset_scope=asset_scope,
                status=status.value,
                is_deleted=False,
                created_by_id="mock-user-admin",
                created_by="管理员用户",
                created_at=updated_at,
                updated_at=updated_at,
                remark="",
            )
            db.add(asset)
            db.commit()
            db.refresh(asset)
            return asset

    def bind_scene_image(self, file_asset_id: int) -> None:
        with self.session_factory() as db:
            db.add(
                SceneCategoryImage(
                    tertiary_category_id=1,
                    file_asset_id=file_asset_id,
                    sort_order=1,
                    created_by_id="mock-user-admin",
                    created_by="管理员用户",
                )
            )
            db.commit()

    def get_asset(self, file_code: str) -> FileAsset:
        with self.session_factory() as db:
            asset = db.scalar(select(FileAsset).where(FileAsset.file_code == file_code))
            assert asset is not None
            return asset


def cleanup_config(**overrides) -> FileAssetCleanupConfig:
    values = {
        "enabled": True,
        "scan_interval": "1H",
        "scan_interval_seconds": parse_duration_seconds("1H"),
        "unreferenced_retention": "1W",
        "unreferenced_retention_seconds": parse_duration_seconds("1W"),
        "batch_limit": 100,
    }
    values.update(overrides)
    return FileAssetCleanupConfig(**values)


def test_parse_duration_seconds_supports_expected_units() -> None:
    assert parse_duration_seconds("30S") == 30
    assert parse_duration_seconds("10M") == 600
    assert parse_duration_seconds("1H") == 3600
    assert parse_duration_seconds("7D") == 7 * 24 * 3600
    assert parse_duration_seconds("2W") == 14 * 24 * 3600
    assert parse_duration_seconds("1m") == 30 * 24 * 3600
    assert parse_duration_seconds("1Y") == 365 * 24 * 3600
    with pytest.raises(ValueError):
        parse_duration_seconds("1h")


def test_file_asset_cleanup_deletes_only_expired_unreferenced_scene_images(
    cleanup_db: FileAssetCleanupTestDb,
) -> None:
    storage = FakeStorage()
    referenced = cleanup_db.create_asset(updated_days_ago=10)
    recent = cleanup_db.create_asset(updated_days_ago=1)
    expired = cleanup_db.create_asset(updated_days_ago=10)
    cleanup_db.bind_scene_image(referenced.id)

    result = cleanup_file_assets_once(
        cleanup_config(),
        session_scope_factory=cleanup_db.session_scope,
        storage_factory=lambda: storage,
        lock_enabled=False,
    )

    assert result.status == "success"
    assert result.candidate_asset_count == 1
    assert result.cleaned_asset_count == 1
    assert storage.deleted_keys == [expired.object_key]
    assert cleanup_db.get_asset(expired.file_code).status == FileAssetStatus.INACTIVE.value
    assert cleanup_db.get_asset(expired.file_code).is_deleted is True
    assert cleanup_db.get_asset(referenced.file_code).status == FileAssetStatus.ACTIVE.value
    assert cleanup_db.get_asset(recent.file_code).status == FileAssetStatus.ACTIVE.value


def test_file_asset_cleanup_keeps_active_when_storage_delete_fails(
    cleanup_db: FileAssetCleanupTestDb,
) -> None:
    storage = FakeStorage()
    expired = cleanup_db.create_asset(updated_days_ago=10)
    storage.failed_keys.add(expired.object_key)

    result = cleanup_file_assets_once(
        cleanup_config(),
        session_scope_factory=cleanup_db.session_scope,
        storage_factory=lambda: storage,
        lock_enabled=False,
    )

    assert result.status == "failed"
    assert result.cleaned_asset_count == 0
    assert result.failed_asset_count == 1
    assert cleanup_db.get_asset(expired.file_code).status == FileAssetStatus.ACTIVE.value
    assert cleanup_db.get_asset(expired.file_code).is_deleted is False


def test_file_asset_cleanup_uses_configured_unreferenced_retention_window(
    cleanup_db: FileAssetCleanupTestDb,
) -> None:
    storage = FakeStorage()
    asset = cleanup_db.create_asset(updated_days_ago=2)

    result = cleanup_file_assets_once(
        cleanup_config(
            unreferenced_retention="1D",
            unreferenced_retention_seconds=parse_duration_seconds("1D"),
        ),
        session_scope_factory=cleanup_db.session_scope,
        storage_factory=lambda: storage,
        lock_enabled=False,
    )

    assert result.unreferenced_retention == "1D"
    assert result.cleaned_asset_count == 1
    assert storage.deleted_keys == [asset.object_key]
