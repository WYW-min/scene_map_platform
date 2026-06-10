from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
from pathlib import Path
from uuid import uuid4

import magic

from app.adapters.file_storage import get_file_storage_provider
from app.core.config import settings
from app.core.exceptions import SceneMapError
from app.domains.enums import FileAssetStatus
from app.models.files import FileAsset
from app.repositories.file_assets import FileAssetRepository
from app.schemas.files import FileAssetItem
from app.services.project import ProjectActor

ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
}
ALLOWED_IMAGE_EXTENSIONS = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


@dataclass(frozen=True)
class SceneImageUpload:
    content: bytes
    filename: str
    content_type: str


class FileAssetService:
    def __init__(self, db) -> None:
        self.db = db
        self.repo = FileAssetRepository(db)
        self.storage = get_file_storage_provider()

    def upload_scene_image(
        self,
        *,
        content: bytes,
        filename: str,
        content_type: str,
        actor: ProjectActor,
    ) -> FileAssetItem:
        asset: FileAsset | None = None
        try:
            asset = self.create_scene_image_asset(
                upload=SceneImageUpload(
                    content=content,
                    filename=filename,
                    content_type=content_type,
                ),
                actor=actor,
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            if asset is not None:
                self.storage.delete_object(asset.object_key)
            raise
        return self.to_item(asset)

    def create_scene_image_asset(
        self,
        *,
        upload: SceneImageUpload,
        actor: ProjectActor,
    ) -> FileAsset:
        clean_filename = Path(upload.filename or "scene-image").name
        normalized_content_type, suffix = self._validate_scene_image(
            content=upload.content,
            filename=clean_filename,
            content_type=upload.content_type,
        )
        object_key = self._scene_image_object_key(suffix)
        stored = self.storage.put_object(
            object_key,
            upload.content,
            content_type=normalized_content_type,
        )
        try:
            asset = self.repo.create(
                file_code=f"FILE-{uuid4().hex}",
                storage_provider=self.storage.provider_name,
                object_key=stored.object_key,
                original_filename=clean_filename,
                content_type=stored.content_type,
                file_size_bytes=stored.size_bytes,
                sha256=hashlib.sha256(upload.content).hexdigest(),
                actor_id=actor.user_id,
                actor_name=actor.display_name,
                asset_scope="scene_category_image",
            )
        except Exception:
            self.storage.delete_object(stored.object_key)
            raise
        return asset

    def get_content(self, file_code: str) -> tuple[bytes, str]:
        asset = self.repo.get_by_code(file_code)
        if asset is None or asset.status != FileAssetStatus.ACTIVE.value:
            raise SceneMapError("NOT_FOUND", "文件不存在", status_code=404)
        try:
            content = self.storage.get_object(asset.object_key)
        except SceneMapError as exc:
            if exc.code == "NOT_FOUND":
                raise SceneMapError(
                    "FILE_NOT_ACCESSIBLE",
                    "文件暂不可访问",
                    data={
                        "file_code": asset.file_code,
                        "storage_provider": asset.storage_provider,
                        "current_storage_provider": self.storage.provider_name,
                        "object_key": asset.object_key,
                        "asset_scope": asset.asset_scope,
                    },
                    status_code=404,
                ) from exc
            raise
        return content, asset.content_type

    def discard_temporary(self, file_code: str, *, actor: ProjectActor) -> bool:
        asset = self.repo.get_by_code(file_code)
        if asset is None or asset.status != FileAssetStatus.ACTIVE.value:
            return False
        if self.repo.is_referenced(asset):
            return False
        if asset.created_by_id != actor.user_id and "admin" not in actor.role_codes:
            raise SceneMapError("FORBIDDEN", "无权限废弃该文件", status_code=403)
        self.storage.delete_object(asset.object_key)
        self.repo.mark_deleted(asset)
        self.db.commit()
        return True

    @staticmethod
    def to_item(asset: FileAsset) -> FileAssetItem:
        return FileAssetItem(
            file_code=asset.file_code,
            url=file_asset_url(asset.file_code),
            original_filename=asset.original_filename,
            content_type=asset.content_type,
            file_size_bytes=asset.file_size_bytes,
        )

    @staticmethod
    def _validate_scene_image(
        *,
        content: bytes,
        filename: str,
        content_type: str,
    ) -> tuple[str, str]:
        if not content:
            raise SceneMapError("INVALID_PARAM", "请上传图片文件")
        if len(content) > settings.file_upload_max_size_bytes:
            raise SceneMapError(
                "INVALID_PARAM",
                f"图片大小不能超过 {settings.file_upload_max_size}",
            )
        suffix = Path(filename).suffix.lower()
        guessed_type = ALLOWED_IMAGE_EXTENSIONS.get(suffix)
        if guessed_type is None:
            raise SceneMapError("INVALID_PARAM", "仅支持上传 jpg、jpeg、png 图片")
        metadata_type = _normalize_image_content_type(content_type)
        detected_type = _detect_image_content_type(content)
        if detected_type is None:
            raise SceneMapError("INVALID_PARAM", "不支持的图片类型")
        if guessed_type != detected_type:
            raise SceneMapError("INVALID_PARAM", "图片文件后缀与内容不一致")
        if content_type.strip() and metadata_type is None:
            raise SceneMapError("INVALID_PARAM", "仅支持上传 jpg、jpeg、png 图片")
        if metadata_type is not None and metadata_type != detected_type:
            raise SceneMapError("INVALID_PARAM", "不支持的图片类型")
        return detected_type, ALLOWED_IMAGE_CONTENT_TYPES[detected_type]

    @staticmethod
    def _scene_image_object_key(suffix: str) -> str:
        today = datetime.now().strftime("%Y/%m/%d")
        return f"scene-category/{today}/{uuid4().hex}{suffix}"


def file_asset_url(file_code: str) -> str:
    return f"/api/v1/files/{file_code}/content"


def _detect_image_content_type(content: bytes) -> str | None:
    detected = str(magic.from_buffer(content, mime=True) or "").strip().lower()
    if detected in ALLOWED_IMAGE_CONTENT_TYPES:
        return detected
    return None


def _normalize_image_content_type(content_type: str) -> str | None:
    value = (content_type or "").split(";", 1)[0].strip().lower()
    if not value:
        return None
    if value == "image/jpg":
        return "image/jpeg"
    if value in ALLOWED_IMAGE_CONTENT_TYPES:
        return value
    return None
