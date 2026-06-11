"""add annotation quality snapshot

Revision ID: 20260601_001
Revises: 20260527_002
Create Date: 2026-06-01 12:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260601_001"
down_revision: str | None = "20260527_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

QUALITY_SNAPSHOT_TABLE = "scm_annotation_quality_snapshot"


def upgrade() -> None:
    op.create_table(
        QUALITY_SNAPSHOT_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("batch_id", sa.Integer(), nullable=False, comment="关联批次ID"),
        sa.Column(
            "batch_code",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="批次业务编号",
        ),
        sa.Column("quality_result", sa.String(length=32), nullable=False, comment="批次级质检结果"),
        sa.Column(
            "package_total", sa.Integer(), nullable=False, server_default="0", comment="质检包数量"
        ),
        sa.Column(
            "reviewed_count", sa.Integer(), nullable=False, server_default="0", comment="已质检数量"
        ),
        sa.Column(
            "pass_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="单条质检通过数量",
        ),
        sa.Column(
            "fail_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="单条质检不通过数量",
        ),
        sa.Column(
            "pass_rate", sa.Float(), nullable=False, server_default="0", comment="单条质检合格率"
        ),
        sa.Column("remark", sa.Text(), nullable=False, comment="质检备注"),
        sa.Column("display_fields", sa.JSON(), nullable=False, comment="展示字段快照"),
        sa.Column("items", sa.JSON(), nullable=False, comment="质检包明细快照"),
        sa.Column(
            "operated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="质检操作人ID",
        ),
        sa.Column(
            "operated_by",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="质检操作人",
        ),
        sa.Column(
            "operated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="质检操作时间",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["scm_annotation_batch.id"],
            name="fk_scm_annotation_quality_snapshot_batch",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="标注批次质检结果快照表",
    )
    op.create_index(
        "ix_scm_annotation_quality_snapshot_batch",
        QUALITY_SNAPSHOT_TABLE,
        ["batch_id", "id"],
    )
    op.create_index(
        "ix_scm_annotation_quality_snapshot_operated",
        QUALITY_SNAPSHOT_TABLE,
        ["operated_at"],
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
            '20260601_001',
            '20260527_002',
            '新增标注质检结果快照',
            '新增标注批次质检结果快照表，用于质检完成后查看当次质检包与单条质检结果。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_scm_annotation_quality_snapshot_operated", table_name=QUALITY_SNAPSHOT_TABLE)
    op.drop_index("ix_scm_annotation_quality_snapshot_batch", table_name=QUALITY_SNAPSHOT_TABLE)
    op.drop_table(QUALITY_SNAPSHOT_TABLE)
