"""add file asset status enum

Revision ID: 20260609_002
Revises: 20260609_001
Create Date: 2026-06-09 11:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260609_002"
down_revision: str | None = "20260609_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FILE_ASSET_STATUS_ITEMS = (
    ("temporary", "临时", 1, "文件已上传但尚未绑定到业务对象。"),
    ("bound", "已绑定", 2, "文件已绑定到业务对象。"),
    ("deleted", "已删除", 3, "文件已被标记删除。"),
)


def upgrade() -> None:
    op.execute(
        """
        INSERT IGNORE INTO sys_dict_type (
            dict_code,
            dict_name,
            description,
            is_enabled,
            created_at,
            updated_at
        )
        VALUES (
            'file_asset_status',
            '文件资产状态',
            '系统流程类枚举：通用文件资产状态。',
            1,
            NOW(),
            NOW()
        )
        """
    )
    for item_value, item_label, sort_order, description in FILE_ASSET_STATUS_ITEMS:
        op.execute(
            f"""
            INSERT IGNORE INTO sys_dict_item (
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
            '20260609_002',
            '20260609_001',
            'add file asset status enum',
            '补充通用文件资产状态系统字典：临时、已绑定、已删除。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260609_002'")
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'file_asset_status'
        """
    )
    op.execute("DELETE FROM sys_dict_type WHERE dict_code = 'file_asset_status'")
