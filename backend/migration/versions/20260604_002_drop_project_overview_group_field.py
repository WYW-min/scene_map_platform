"""drop project overview group field

Revision ID: 20260604_002
Revises: 20260604_001
Create Date: 2026-06-04 16:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260604_002"
down_revision: str | None = "20260604_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("scm_project", "overview_group_field_name")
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
            '20260604_002',
            '20260604_001',
            'drop project overview group field',
            '删除已被项目数据展示配置取代的数据概览分组字段。',
            NOW()
        )
        """
    )


def downgrade() -> None:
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
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260604_002'")
