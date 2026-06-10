"""add scene category status

Revision ID: 20260610_001
Revises: 20260609_004
Create Date: 2026-06-10 11:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260610_001"
down_revision: str | None = "20260609_004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCENE_CATEGORY_STATUS_ITEMS = (
    ("draft", "草稿", 1, "场景信息不可被标准规则等后续业务新引用。"),
    ("official", "正式", 2, "场景信息可被标准规则等后续业务新引用。"),
)


def upgrade() -> None:
    op.add_column(
        "scm_scene_category_tertiary",
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="official",
            comment="场景信息状态：draft=草稿，official=正式",
        ),
    )
    op.alter_column(
        "scm_scene_category_tertiary",
        "status",
        existing_type=sa.String(length=32),
        existing_nullable=False,
        server_default="draft",
        comment="场景信息状态：draft=草稿，official=正式",
    )
    op.create_index(
        "ix_scm_scene_category_tertiary_status_updated",
        "scm_scene_category_tertiary",
        ["status", "updated_at"],
    )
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
            'scene_category_status',
            '场景信息状态',
            '系统流程类枚举：三级场景信息是否允许被后续业务新引用。',
            1,
            NOW(),
            NOW()
        )
        """
    )
    for item_value, item_label, sort_order, description in SCENE_CATEGORY_STATUS_ITEMS:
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
            WHERE dict_code = 'scene_category_status'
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
            '20260610_001',
            '20260609_004',
            'add scene category status',
            '三级场景信息新增 draft/official 状态；历史数据回填为 official，新建默认 draft。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260610_001'")
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'scene_category_status'
        """
    )
    op.execute("DELETE FROM sys_dict_type WHERE dict_code = 'scene_category_status'")
    op.drop_index(
        "ix_scm_scene_category_tertiary_status_updated",
        table_name="scm_scene_category_tertiary",
    )
    op.drop_column("scm_scene_category_tertiary", "status")

