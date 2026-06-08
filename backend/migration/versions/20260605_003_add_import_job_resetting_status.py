"""add resetting status for import jobs

Revision ID: 20260605_003
Revises: 20260605_002
Create Date: 2026-06-05 16:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260605_003"
down_revision: str | None = "20260605_002"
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
            'resetting',
            '取消写入中',
            4,
            '用户已请求取消当前写入，系统正在回退到待写入。',
            1,
            0,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'import_job_status'
        """
    )
    for item_value, sort_order in (
        ("succeeded", 5),
        ("failed_retryable", 6),
        ("failed", 7),
        ("cancelling", 8),
        ("cancelled", 9),
        ("expired", 10),
    ):
        op.execute(
            f"""
            UPDATE sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            SET i.sort_order = {sort_order},
                i.updated_at = NOW()
            WHERE t.dict_code = 'import_job_status'
              AND i.item_value = '{item_value}'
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
            '20260605_003',
            '20260605_002',
            'add import job resetting status',
            '补充通用导入任务取消写入中过渡状态，用于回退到待写入。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260605_003'")
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'import_job_status'
          AND i.item_value = 'resetting'
        """
    )
    for item_value, sort_order in (
        ("succeeded", 4),
        ("failed_retryable", 5),
        ("failed", 6),
        ("cancelling", 7),
        ("cancelled", 8),
        ("expired", 9),
    ):
        op.execute(
            f"""
            UPDATE sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            SET i.sort_order = {sort_order},
                i.updated_at = NOW()
            WHERE t.dict_code = 'import_job_status'
              AND i.item_value = '{item_value}'
            """
        )
