from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.time import utc_now


class FileAsset(Base):
    __tablename__ = "scm_file_asset"
    __table_args__ = (
        UniqueConstraint("file_code", name="uq_scm_file_asset_file_code"),
        Index(
            "ix_scm_file_asset_scope_status_updated",
            "asset_scope",
            "status",
            "is_deleted",
            "updated_at",
        ),
        {"comment": "通用文件资产表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    file_code: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="文件业务编号"
    )
    storage_provider: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="文件存储适配器"
    )
    object_key: Mapped[str] = mapped_column(
        String(512), nullable=False, comment="对象存储 key"
    )
    original_filename: Mapped[str] = mapped_column(
        String(255), default="", nullable=False, comment="原始文件名"
    )
    content_type: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="文件 MIME 类型"
    )
    file_size_bytes: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="文件大小，单位字节"
    )
    sha256: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="文件内容 SHA256"
    )
    asset_scope: Mapped[str] = mapped_column(
        String(64),
        default="scene_category_image",
        nullable=False,
        comment="文件来源业务场景",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="active",
        nullable=False,
        comment="文件状态：active=有效，inactive=无效",
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )
    remark: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="备注"
    )
