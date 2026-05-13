"""add schema migration log

Revision ID: 20260513_003
Revises: 20260513_002
Create Date: 2026-05-13 17:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260513_003"
down_revision: str | None = "20260513_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alembic_migration_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("revision", sa.String(length=64), nullable=False, comment="迁移版本号"),
        sa.Column("down_revision", sa.String(length=64), nullable=True, comment="上一迁移版本号"),
        sa.Column("title", sa.String(length=120), nullable=False, comment="迁移标题"),
        sa.Column("description", sa.Text(), nullable=False, comment="迁移内容说明"),
        sa.Column("applied_at", sa.DateTime(), nullable=False, comment="记录写入时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("revision", name="uq_alembic_migration_log_revision"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="数据库迁移版本说明表",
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
        VALUES
            (
                '20260513_001',
                NULL,
                '创建项目信息基础表',
                '创建项目信息主表、项目依赖数据源、任务列表展示字段、标注项、标注结果选项等基础表。',
                NOW()
            ),
            (
                '20260513_002',
                '20260513_001',
                '新增数据源字段快照与外键级联',
                '新增数据源字段元信息快照表，补齐配置表外键级联删除，补充表和关键字段注释，并回填历史字段快照。',
                NOW()
            ),
            (
                '20260513_003',
                '20260513_002',
                '新增迁移版本说明记录',
                '创建 alembic_migration_log 迁移版本说明表，记录各版本标题、说明、上下游版本和写入时间，便于查看版本迭代内容。',
                NOW()
            )
        """
    )


def downgrade() -> None:
    op.drop_table("alembic_migration_log")
