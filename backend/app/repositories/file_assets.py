from __future__ import annotations

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.domains.enums import FileAssetStatus
from app.models.files import FileAsset
from app.models.projects import SceneCategoryImage
from app.models.time import utc_now


class FileAssetRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        file_code: str,
        storage_provider: str,
        object_key: str,
        original_filename: str,
        content_type: str,
        file_size_bytes: int,
        sha256: str,
        actor_id: str,
        actor_name: str,
        asset_scope: str = "scene_category_image",
    ) -> FileAsset:
        item = FileAsset(
            file_code=file_code,
            storage_provider=storage_provider,
            object_key=object_key,
            original_filename=original_filename,
            content_type=content_type,
            file_size_bytes=file_size_bytes,
            sha256=sha256,
            asset_scope=asset_scope,
            status=FileAssetStatus.ACTIVE.value,
            is_deleted=False,
            created_by_id=actor_id,
            created_by=actor_name,
        )
        self.db.add(item)
        self.db.flush()
        return item

    def get_by_code(self, file_code: str) -> FileAsset | None:
        return self.db.scalar(
            select(FileAsset).where(
                FileAsset.file_code == file_code,
                FileAsset.is_deleted.is_(False),
            )
        )

    def list_by_codes(self, file_codes: list[str]) -> dict[str, FileAsset]:
        if not file_codes:
            return {}
        rows = self.db.scalars(
            select(FileAsset).where(
                FileAsset.file_code.in_(file_codes),
                FileAsset.is_deleted.is_(False),
            )
        ).all()
        return {item.file_code: item for item in rows}

    def mark_bound(self, file_assets: list[FileAsset]) -> None:
        for item in file_assets:
            item.status = FileAssetStatus.ACTIVE.value
        self.db.flush()

    def mark_deleted(self, file_asset: FileAsset) -> None:
        file_asset.status = FileAssetStatus.INACTIVE.value
        file_asset.is_deleted = True
        self.db.flush()

    def is_referenced(self, file_asset: FileAsset) -> bool:
        if file_asset.asset_scope == "scene_category_image":
            return bool(
                self.db.scalar(
                    select(
                        exists().where(SceneCategoryImage.file_asset_id == file_asset.id)
                    )
                )
            )
        return True

    def touch_by_ids(self, file_asset_ids: set[int]) -> None:
        if not file_asset_ids:
            return
        now = utc_now()
        for item in self.db.scalars(
            select(FileAsset).where(FileAsset.id.in_(file_asset_ids))
        ).all():
            item.updated_at = now
        self.db.flush()
