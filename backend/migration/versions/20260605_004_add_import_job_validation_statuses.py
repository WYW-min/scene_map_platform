"""add validation statuses for import jobs

Revision ID: 20260605_004
Revises: 20260605_003
Create Date: 2026-06-05 19:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260605_004"
down_revision: str | None = "20260605_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for item_value, item_label, sort_order, description in (
        ("validating", "校验中", 1, "导入任务正在校验。"),
        ("validation_rejected", "校验未通过", 3, "导入任务已完成校验，但数据未通过业务校验。"),
        ("validation_error", "校验异常", 4, "导入任务校验过程异常，未完成校验。"),
    ):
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
            WHERE dict_code = 'import_job_status'
            """
        )
    for item_value, item_label, sort_order in (
        ("validated", "校验通过", 2),
        ("running", "写入中", 5),
        ("paused", "已中断", 6),
        ("resetting", "取消写入中", 7),
        ("succeeded", "写入成功", 8),
        ("failed_retryable", "可重试失败", 9),
        ("failed", "失败", 10),
        ("cancelling", "取消中", 11),
        ("cancelled", "已取消", 12),
        ("expired", "已过期", 13),
    ):
        op.execute(
            f"""
            UPDATE sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            SET i.item_label = '{item_label}',
                i.sort_order = {sort_order},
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
            '20260605_004',
            '20260605_003',
            'add import job validation statuses',
            '补充通用导入任务校验中、校验未通过、校验异常状态，用于异步校验流程。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260605_004'")
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'import_job_status'
          AND i.item_value IN ('validating', 'validation_rejected', 'validation_error')
        """
    )
    for item_value, item_label, sort_order in (
        ("validated", "已校验", 1),
        ("running", "写入中", 2),
        ("paused", "已中断", 3),
        ("resetting", "取消写入中", 4),
        ("succeeded", "写入成功", 5),
        ("failed_retryable", "可重试失败", 6),
        ("failed", "失败", 7),
        ("cancelling", "取消中", 8),
        ("cancelled", "已取消", 9),
        ("expired", "已过期", 10),
    ):
        op.execute(
            f"""
            UPDATE sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            SET i.item_label = '{item_label}',
                i.sort_order = {sort_order},
                i.updated_at = NOW()
            WHERE t.dict_code = 'import_job_status'
              AND i.item_value = '{item_value}'
            """
        )
