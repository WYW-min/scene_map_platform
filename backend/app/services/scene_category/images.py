from __future__ import annotations

from app.core.exceptions import SceneMapError
from app.domains.enums import FileAssetStatus
from app.models.files import FileAsset
from app.repositories.file_assets import FileAssetRepository
from app.repositories.scene_categories import SceneCategoryRepository
from app.services.file_assets import (
    ALLOWED_IMAGE_CONTENT_TYPES,
    FileAssetService,
    SceneImageUpload,
)
from app.services.project import ProjectActor

SCENE_CATEGORY_IMAGE_MAX_COUNT = 5


class SceneCategoryImageService:
    def __init__(
        self,
        db,
        *,
        scene_repo: SceneCategoryRepository,
        file_repo: FileAssetRepository,
    ) -> None:
        self.db = db
        self.scene_repo = scene_repo
        self.file_repo = file_repo

    def resolve_image_assets(self, file_codes: list[str]) -> list[FileAsset]:
        clean_codes = [str(code or "").strip() for code in file_codes if str(code or "").strip()]
        if len(clean_codes) > SCENE_CATEGORY_IMAGE_MAX_COUNT:
            raise SceneMapError("INVALID_PARAM", "场景图片最多上传 5 张")
        if len(set(clean_codes)) != len(clean_codes):
            raise SceneMapError("INVALID_PARAM", "场景图片不能重复")
        assets_by_code = self.file_repo.list_by_codes(clean_codes)
        assets: list[FileAsset] = []
        for file_code in clean_codes:
            asset = assets_by_code.get(file_code)
            if asset is None or asset.status != FileAssetStatus.ACTIVE.value:
                raise SceneMapError(
                    "INVALID_PARAM",
                    f"场景图片不存在或已删除：{file_code}",
                )
            if asset.content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
                raise SceneMapError(
                    "INVALID_PARAM",
                    f"文件不是支持的场景图片：{file_code}",
                )
            assets.append(asset)
        return assets

    def replace_level_3_images(
        self,
        level_3_id: int,
        file_codes: list[str],
        *,
        actor: ProjectActor,
        uploaded_assets: list[FileAsset] | None = None,
    ) -> None:
        uploaded_assets = uploaded_assets or []
        assets = self.resolve_image_assets(file_codes)
        if len(assets) + len(uploaded_assets) > SCENE_CATEGORY_IMAGE_MAX_COUNT:
            raise SceneMapError("INVALID_PARAM", "场景图片最多上传 5 张")
        assets = assets + uploaded_assets
        removed_file_asset_ids = self.scene_repo.replace_level_3_images(
            level_3_id=level_3_id,
            file_assets=assets,
            actor_id=actor.user_id,
            actor_name=actor.display_name,
        )
        self.file_repo.mark_bound(assets)
        self.file_repo.touch_by_ids(removed_file_asset_ids)

    def create_uploaded_image_assets(
        self,
        image_uploads: list[SceneImageUpload],
        *,
        actor: ProjectActor,
    ) -> list[FileAsset]:
        if not image_uploads:
            return []
        assets: list[FileAsset] = []
        service = FileAssetService(self.db)
        try:
            for upload in image_uploads:
                assets.append(service.create_scene_image_asset(upload=upload, actor=actor))
        except Exception:
            self.delete_uploaded_image_objects(assets)
            raise
        return assets

    def delete_uploaded_image_objects(self, assets: list[FileAsset]) -> None:
        self.delete_uploaded_image_object_keys(self.uploaded_image_object_keys(assets))

    @staticmethod
    def uploaded_image_object_keys(assets: list[FileAsset]) -> list[str]:
        return [asset.object_key for asset in assets]

    def delete_uploaded_image_object_keys(self, object_keys: list[str]) -> None:
        if not object_keys:
            return
        service = FileAssetService(self.db)
        for object_key in object_keys:
            service.storage.delete_object(object_key)

