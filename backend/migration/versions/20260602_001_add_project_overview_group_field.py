"""add project overview group field

Revision ID: 20260602_001
Revises: 20260601_003
Create Date: 2026-06-02 18:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260602_001"
down_revision: str | None = "20260601_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "scm_project",
        sa.Column(
            "overview_group_field_name",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="数据概览分组字段名，用于按样本快照字段值统计识别准确率",
        ),
    )
    op.alter_column("scm_project", "overview_group_field_name", server_default=None)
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
            '20260602_001',
            '20260601_003',
            'add project overview group field',
            '为项目信息新增数据概览分组字段，用于数据标注概览按项目配置字段分组统计识别准确率。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_column("scm_project", "overview_group_field_name")
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260602_001'")
