"""add rejected annotation task status

Revision ID: 20260601_002
Revises: 20260601_001
Create Date: 2026-06-01 15:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260601_002"
down_revision: str | None = "20260601_001"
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
            is_deleted,
            created_at,
            updated_at
        )
        SELECT
            id,
            'rejected',
            '已打回',
            3,
            '任务已被批次质检打回，保留上一次标注结果，等待重新标注。',
            1,
            0,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'annotation_task_status'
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
            '20260601_002',
            '20260601_001',
            '新增标注任务已打回状态',
            '为标注任务状态字典新增 rejected/已打回，用于批次质检打回后的返工轮次进度统计。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'annotation_task_status'
          AND i.item_value = 'rejected'
        """
    )
