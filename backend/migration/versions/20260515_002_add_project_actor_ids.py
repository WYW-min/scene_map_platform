"""add project creator and updater user ids

Revision ID: 20260515_002
Revises: 20260515_001
Create Date: 2026-05-15 09:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260515_002"
down_revision: str | None = "20260515_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "scene_map_project",
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人外部用户唯一标识",
        ),
    )
    op.add_column(
        "scene_map_project",
        sa.Column(
            "updated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="更新人外部用户唯一标识",
        ),
    )
    op.create_index("ix_scene_map_project_created_by_id", "scene_map_project", ["created_by_id"])
    op.create_index("ix_scene_map_project_updated_by_id", "scene_map_project", ["updated_by_id"])
    op.alter_column("scene_map_project", "created_by_id", server_default=None)
    op.alter_column("scene_map_project", "updated_by_id", server_default=None)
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
            '20260515_002',
            '20260515_001',
            '新增项目创建人与更新人用户ID',
            '为 scene_map_project 增加 created_by_id 和 updated_by_id，后续创建人、更新人均来自当前登录用户；负责人继续来自认证中心应用用户列表并由后端校验。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_002'")
    op.drop_index("ix_scene_map_project_updated_by_id", table_name="scene_map_project")
    op.drop_index("ix_scene_map_project_created_by_id", table_name="scene_map_project")
    op.drop_column("scene_map_project", "updated_by_id")
    op.drop_column("scene_map_project", "created_by_id")
