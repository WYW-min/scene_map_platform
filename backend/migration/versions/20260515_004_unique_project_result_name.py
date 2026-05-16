"""add unique project annotation result name

Revision ID: 20260515_004
Revises: 20260515_003
Create Date: 2026-05-15 10:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260515_004"
down_revision: str | None = "20260515_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_scene_map_project_annotation_result_option_project_name",
        "scene_map_project_annotation_result_option",
        ["project_id", "result_name"],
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
            '20260515_004',
            '20260515_003',
            '约束项目标注结果名称唯一',
            '为 scene_map_project_annotation_result_option 增加 project_id + result_name 唯一约束；标注结果编码改为创建时生成的 UUID 稳定内部编码，展示名可改但同一项目内不可重复。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_004'")
    op.drop_constraint(
        "uq_scene_map_project_annotation_result_option_project_name",
        "scene_map_project_annotation_result_option",
        type_="unique",
    )
