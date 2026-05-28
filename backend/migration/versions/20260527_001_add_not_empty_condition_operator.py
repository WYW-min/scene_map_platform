"""add not empty condition operator

Revision ID: 20260527_001
Revises: 20260526_006
Create Date: 2026-05-27 15:45:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260527_001"
down_revision: str | None = "20260526_006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT IGNORE INTO sys_dict_item (
            dict_type_id,
            item_value,
            item_label,
            sort_order,
            description,
            is_enabled,
            created_at,
            updated_at
        )
        SELECT
            id,
            '不为空',
            '不为空',
            4,
            '非空值判断。',
            1,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'condition_operator'
        """
    )
    op.execute(
        """
        UPDATE sys_dict_item item
        JOIN sys_dict_type type ON type.id = item.dict_type_id
        SET item.sort_order = CASE item.item_value
            WHEN '包含' THEN 1
            WHEN '不包含' THEN 2
            WHEN '为空' THEN 3
            WHEN '不为空' THEN 4
            WHEN '等于' THEN 5
            WHEN '不等于' THEN 6
            WHEN '大于' THEN 7
            WHEN '大于等于' THEN 8
            WHEN '小于' THEN 9
            WHEN '小于等于' THEN 10
            WHEN '介于' THEN 11
            WHEN '不介于' THEN 12
            ELSE item.sort_order
        END,
        item.updated_at = NOW()
        WHERE type.dict_code = 'condition_operator'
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
            '20260527_001',
            '20260526_006',
            '补充不为空条件操作符',
            '为标准规则项与样本筛选条件共用操作符补充“不为空”，并调整条件操作符排序。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE item FROM sys_dict_item item
        JOIN sys_dict_type type ON type.id = item.dict_type_id
        WHERE type.dict_code = 'condition_operator'
          AND item.item_value = '不为空'
        """
    )
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260527_001'")
