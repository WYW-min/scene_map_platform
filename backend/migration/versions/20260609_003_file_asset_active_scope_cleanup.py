"""file asset active scope cleanup

Revision ID: 20260609_003
Revises: 20260609_002
Create Date: 2026-06-09 15:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260609_003"
down_revision: str | None = "20260609_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FILE_ASSET_STATUS_ITEMS = (
    ("active", "有效", 1, "文件资产有效，引用关系由业务绑定表实时判断。"),
    ("inactive", "无效", 2, "文件资产已废弃或对象文件已清理。"),
)


def upgrade() -> None:
    op.add_column(
        "scm_file_asset",
        sa.Column(
            "asset_scope",
            sa.String(length=64),
            nullable=False,
            server_default="scene_category_image",
            comment="文件来源业务场景",
        ),
    )
    op.execute(
        """
        UPDATE scm_file_asset
        SET status = CASE
            WHEN status IN ('temporary', 'bound') THEN 'active'
            WHEN status = 'deleted' THEN 'inactive'
            ELSE status
        END
        """
    )
    op.alter_column(
        "scm_file_asset",
        "status",
        existing_type=sa.String(length=32),
        server_default="active",
        existing_nullable=False,
        comment="文件状态：active=有效，inactive=无效",
    )
    op.drop_index("ix_scm_file_asset_status_created", table_name="scm_file_asset")
    op.create_index(
        "ix_scm_file_asset_scope_status_updated",
        "scm_file_asset",
        ["asset_scope", "status", "is_deleted", "updated_at"],
    )
    op.create_index(
        "ix_scm_scene_category_image_file_asset",
        "scm_scene_category_image",
        ["file_asset_id"],
    )
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'file_asset_status'
          AND i.item_value IN ('temporary', 'bound', 'deleted')
        """
    )
    for item_value, item_label, sort_order, description in FILE_ASSET_STATUS_ITEMS:
        op.execute(
            f"""
            INSERT INTO sys_dict_item (
                dict_type_id,
                item_value,
                item_label,
                sort_order,
                description,
                is_enabled,
                is_deleted,
                created_at,
                updated_at
            )
            SELECT
                id,
                '{item_value}',
                '{item_label}',
                {sort_order},
                '{description}',
                1,
                0,
                NOW(),
                NOW()
            FROM sys_dict_type
            WHERE dict_code = 'file_asset_status'
            ON DUPLICATE KEY UPDATE
                item_label = VALUES(item_label),
                sort_order = VALUES(sort_order),
                description = VALUES(description),
                is_enabled = VALUES(is_enabled),
                is_deleted = VALUES(is_deleted),
                updated_at = VALUES(updated_at)
            """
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
            '20260609_003',
            '20260609_002',
            'file asset active scope cleanup',
            '将文件资产状态收敛为 active/inactive，新增 asset_scope 与清理查询索引。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260609_003'")
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'file_asset_status'
          AND i.item_value IN ('active', 'inactive')
        """
    )
    op.drop_index(
        "ix_scm_scene_category_image_file_asset",
        table_name="scm_scene_category_image",
    )
    op.drop_index("ix_scm_file_asset_scope_status_updated", table_name="scm_file_asset")
    op.create_index(
        "ix_scm_file_asset_status_created",
        "scm_file_asset",
        ["status", "created_at"],
    )
    op.execute(
        """
        UPDATE scm_file_asset
        SET status = CASE
            WHEN status = 'active' THEN 'bound'
            WHEN status = 'inactive' THEN 'deleted'
            ELSE status
        END
        """
    )
    op.alter_column(
        "scm_file_asset",
        "status",
        existing_type=sa.String(length=32),
        server_default="temporary",
        existing_nullable=False,
        comment="文件状态：temporary=临时，bound=已绑定，deleted=已删除",
    )
    op.drop_column("scm_file_asset", "asset_scope")
