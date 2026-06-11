"""add file assets and scene category images

Revision ID: 20260609_001
Revises: 20260605_004
Create Date: 2026-06-09 10:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260609_001"
down_revision: str | None = "20260605_004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scm_file_asset",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("file_code", sa.String(length=64), nullable=False, comment="文件业务编号"),
        sa.Column(
            "storage_provider", sa.String(length=32), nullable=False, comment="文件存储适配器"
        ),
        sa.Column("object_key", sa.String(length=512), nullable=False, comment="对象存储 key"),
        sa.Column(
            "original_filename",
            sa.String(length=255),
            nullable=False,
            server_default="",
            comment="原始文件名",
        ),
        sa.Column("content_type", sa.String(length=80), nullable=False, comment="文件 MIME 类型"),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, comment="文件大小，单位字节"),
        sa.Column("sha256", sa.String(length=64), nullable=False, comment="文件内容 SHA256"),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="temporary",
            comment="文件状态：temporary=临时，bound=已绑定，deleted=已删除",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
            comment="软删除标识",
        ),
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人外部用户唯一标识",
        ),
        sa.Column(
            "created_by",
            sa.String(length=80),
            nullable=False,
            server_default="system",
            comment="创建人",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="创建时间",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="更新时间",
        ),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("file_code", name="uq_scm_file_asset_file_code"),
        comment="通用文件资产表",
    )
    op.create_index(
        "ix_scm_file_asset_status_created",
        "scm_file_asset",
        ["status", "created_at"],
    )
    op.create_table(
        "scm_scene_category_image",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("tertiary_category_id", sa.Integer(), nullable=False, comment="关联三级分类ID"),
        sa.Column("file_asset_id", sa.Integer(), nullable=False, comment="关联文件资产ID"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="展示顺序"),
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人外部用户唯一标识",
        ),
        sa.Column(
            "created_by",
            sa.String(length=80),
            nullable=False,
            server_default="system",
            comment="创建人",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(["file_asset_id"], ["scm_file_asset.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tertiary_category_id"], ["scm_scene_category_tertiary.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tertiary_category_id",
            "file_asset_id",
            name="uq_scm_scene_category_image_category_file",
        ),
        comment="场景三级分类图片绑定表",
    )
    op.create_index(
        "ix_scm_scene_category_image_category_sort",
        "scm_scene_category_image",
        ["tertiary_category_id", "sort_order"],
    )
    op.execute(
        """
        INSERT IGNORE INTO alembic_migration_log (
            revision,
            down_revision,
            title,
            description,
            applied_at
        )
        VALUES (
            '20260609_001',
            '20260605_004',
            'add file assets and scene category images',
            '新增通用文件资产表与场景三级分类图片绑定表，用于场景信息图片上传、预览和维护。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_scm_scene_category_image_category_sort",
        table_name="scm_scene_category_image",
    )
    op.drop_table("scm_scene_category_image")
    op.drop_index("ix_scm_file_asset_status_created", table_name="scm_file_asset")
    op.drop_table("scm_file_asset")
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260609_001'")
