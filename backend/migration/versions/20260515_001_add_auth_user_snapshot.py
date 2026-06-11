"""add auth application user snapshot

Revision ID: 20260515_001
Revises: 20260514_001
Create Date: 2026-05-15 08:45:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260515_001"
down_revision: str | None = "20260514_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scene_map_auth_user_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("provider", sa.String(length=32), nullable=False, comment="认证适配器"),
        sa.Column(
            "external_uid", sa.String(length=128), nullable=False, comment="外部用户唯一标识"
        ),
        sa.Column("username", sa.String(length=128), nullable=False, comment="外部登录名"),
        sa.Column("display_name", sa.String(length=120), nullable=False, comment="用户展示名称"),
        sa.Column("title", sa.String(length=120), nullable=False, comment="岗位名称"),
        sa.Column(
            "department_name", sa.Text(), nullable=False, comment="外部部门名称列表，按换行分隔保存"
        ),
        sa.Column("avatar", sa.String(length=500), nullable=False, comment="头像地址"),
        sa.Column("email", sa.String(length=160), nullable=False, comment="邮箱"),
        sa.Column("phone", sa.String(length=64), nullable=False, comment="手机号"),
        sa.Column("dingtalk_id", sa.String(length=128), nullable=False, comment="钉钉ID"),
        sa.Column("beisen_user_id", sa.String(length=128), nullable=False, comment="北森用户ID"),
        sa.Column("beisen_job_number", sa.String(length=128), nullable=False, comment="北森工号"),
        sa.Column("is_active", sa.Boolean(), nullable=False, comment="快照是否有效"),
        sa.Column("last_synced_at", sa.DateTime(), nullable=False, comment="最近同步时间"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "external_uid", name="uq_scene_map_auth_user_snapshot_uid"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="认证中心应用用户快照表",
    )
    op.create_index(
        "ix_scene_map_auth_user_snapshot_provider_name",
        "scene_map_auth_user_snapshot",
        ["provider", "display_name"],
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
            '20260515_001',
            '20260514_001',
            '新增认证中心应用用户快照',
            '创建 scene_map_auth_user_snapshot 表，用于保存认证适配器返回的应用用户列表；负责人候选优先实时读取认证中心，失败时回退到该快照。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_001'")
    op.drop_index(
        "ix_scene_map_auth_user_snapshot_provider_name",
        table_name="scene_map_auth_user_snapshot",
    )
    op.drop_table("scene_map_auth_user_snapshot")
