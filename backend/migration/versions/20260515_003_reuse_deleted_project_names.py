"""allow project names to be reused after soft delete

Revision ID: 20260515_003
Revises: 20260515_002
Create Date: 2026-05-15 09:45:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260515_003"
down_revision: str | None = "20260515_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_scene_map_project_name", "scene_map_project", type_="unique")
    op.add_column(
        "scene_map_project",
        sa.Column(
            "active_project_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `project_name` else null end",
                persisted=True,
            ),
            nullable=True,
            comment="未删除项目名称，用于活动项目唯一约束",
        ),
    )
    op.create_unique_constraint(
        "uq_scene_map_project_active_name",
        "scene_map_project",
        ["active_project_name"],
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
            '20260515_003',
            '20260515_002',
            '允许软删除项目名称复用',
            '移除 scene_map_project.project_name 的全表唯一约束，新增 active_project_name 生成列并对未删除项目名称建立唯一约束；软删除项目不再阻塞同名新项目创建。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_003'")
    op.drop_constraint("uq_scene_map_project_active_name", "scene_map_project", type_="unique")
    op.drop_column("scene_map_project", "active_project_name")
    op.create_unique_constraint("uq_scene_map_project_name", "scene_map_project", ["project_name"])
