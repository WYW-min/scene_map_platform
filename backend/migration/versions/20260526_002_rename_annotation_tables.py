"""rename annotation tables

Revision ID: 20260526_002
Revises: 20260526_001
Create Date: 2026-05-26 18:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260526_002"
down_revision: str | None = "20260526_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_BATCH_TABLE = "scene_map_batch"
OLD_CONDITION_TABLE = "scene_map_batch_filter_condition"
OLD_TASK_TABLE = "scene_map_annotation_task"
ASSIGNMENT_TABLE = "scene_map_annotation_task_assignment"
OLD_RESULT_TABLE = "scene_map_annotation_record"

BATCH_TABLE = "scene_map_annotation_batch"
CONDITION_TABLE = "scene_map_annotation_batch_condition"
TASK_TABLE = "scene_map_annotation_batch_task"
RESULT_TABLE = "scene_map_annotation_task_result"


def upgrade() -> None:
    _drop_old_constraints()
    _drop_old_indexes()

    op.rename_table(OLD_BATCH_TABLE, BATCH_TABLE)
    op.rename_table(OLD_CONDITION_TABLE, CONDITION_TABLE)
    op.rename_table(OLD_TASK_TABLE, TASK_TABLE)
    op.rename_table(OLD_RESULT_TABLE, RESULT_TABLE)
    op.alter_column(
        TASK_TABLE,
        "current_record_id",
        new_column_name="current_result_id",
        existing_type=sa.Integer(),
        existing_nullable=True,
        existing_comment="当前有效标注记录ID",
        comment="当前有效标注结果ID",
    )

    _create_new_constraints()
    _create_new_indexes()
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
            '20260526_002',
            '20260526_001',
            '规范数据标注表命名',
            '将数据标注批次、批次条件、批次任务、任务结果表统一调整到 scene_map_annotation 业务域命名。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    _drop_new_constraints()
    _drop_new_indexes()

    op.rename_table(RESULT_TABLE, OLD_RESULT_TABLE)
    op.alter_column(
        TASK_TABLE,
        "current_result_id",
        new_column_name="current_record_id",
        existing_type=sa.Integer(),
        existing_nullable=True,
        existing_comment="当前有效标注结果ID",
        comment="当前有效标注记录ID",
    )
    op.rename_table(TASK_TABLE, OLD_TASK_TABLE)
    op.rename_table(CONDITION_TABLE, OLD_CONDITION_TABLE)
    op.rename_table(BATCH_TABLE, OLD_BATCH_TABLE)

    _create_old_constraints()
    _create_old_indexes()


def _drop_old_constraints() -> None:
    op.drop_constraint(
        "fk_scene_map_annotation_record_result", OLD_RESULT_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_record_item", OLD_RESULT_TABLE, type_="foreignkey")
    op.drop_constraint("fk_scene_map_annotation_record_batch", OLD_RESULT_TABLE, type_="foreignkey")
    op.drop_constraint("fk_scene_map_annotation_record_task", OLD_RESULT_TABLE, type_="foreignkey")
    op.drop_constraint(
        "fk_scene_map_annotation_task_assignment_batch", ASSIGNMENT_TABLE, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_annotation_task_assignment_task", ASSIGNMENT_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_task_batch", OLD_TASK_TABLE, type_="foreignkey")
    op.drop_constraint("uq_scene_map_annotation_task_batch_sample", OLD_TASK_TABLE, type_="unique")
    op.drop_constraint(
        "fk_scene_map_batch_filter_condition_batch", OLD_CONDITION_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_batch_project", OLD_BATCH_TABLE, type_="foreignkey")
    op.drop_constraint("uq_scene_map_batch_batch_code", OLD_BATCH_TABLE, type_="unique")


def _drop_old_indexes() -> None:
    op.drop_index("ix_scene_map_annotation_record_batch_result", table_name=OLD_RESULT_TABLE)
    op.drop_index("ix_scene_map_annotation_record_task_current", table_name=OLD_RESULT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_batch", table_name=ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_task", table_name=ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_handler", table_name=OLD_TASK_TABLE)
    op.drop_index("ix_scene_map_annotation_task_batch_status", table_name=OLD_TASK_TABLE)
    op.drop_index("ix_scene_map_batch_filter_condition_batch_type", table_name=OLD_CONDITION_TABLE)
    op.drop_index("ix_scene_map_batch_project_created", table_name=OLD_BATCH_TABLE)
    op.drop_index("ix_scene_map_batch_project_status", table_name=OLD_BATCH_TABLE)


def _create_new_constraints() -> None:
    op.create_foreign_key(
        "fk_scene_map_annotation_batch_project",
        BATCH_TABLE,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_annotation_batch_batch_code", BATCH_TABLE, ["batch_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_batch_condition_batch",
        CONDITION_TABLE,
        BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_batch_task_batch",
        TASK_TABLE,
        BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_annotation_batch_task_batch_sample",
        TASK_TABLE,
        ["batch_id", "source_sample_id"],
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_assignment_task",
        ASSIGNMENT_TABLE,
        TASK_TABLE,
        ["task_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_assignment_batch",
        ASSIGNMENT_TABLE,
        BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_result_task",
        RESULT_TABLE,
        TASK_TABLE,
        ["task_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_result_batch",
        RESULT_TABLE,
        BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_result_item",
        RESULT_TABLE,
        "scene_map_project_annotation_item",
        ["item_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_result_result",
        RESULT_TABLE,
        "scene_map_project_annotation_result_option",
        ["result_option_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def _create_new_indexes() -> None:
    op.create_index(
        "ix_scene_map_annotation_batch_project_status", BATCH_TABLE, ["project_id", "status"]
    )
    op.create_index(
        "ix_scene_map_annotation_batch_project_created", BATCH_TABLE, ["project_id", "created_at"]
    )
    op.create_index(
        "ix_scene_map_annotation_batch_condition_batch_type",
        CONDITION_TABLE,
        ["batch_id", "condition_type", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_annotation_batch_task_batch_status", TASK_TABLE, ["batch_id", "status"]
    )
    op.create_index(
        "ix_scene_map_annotation_batch_task_handler", TASK_TABLE, ["current_handler_id", "status"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_task", ASSIGNMENT_TABLE, ["task_id", "operated_at"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_batch",
        ASSIGNMENT_TABLE,
        ["batch_id", "operated_at"],
    )
    op.create_index(
        "ix_scene_map_annotation_task_result_task_current", RESULT_TABLE, ["task_id", "is_current"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_result_batch_result",
        RESULT_TABLE,
        ["batch_id", "result_code"],
    )


def _drop_new_constraints() -> None:
    op.drop_constraint(
        "fk_scene_map_annotation_task_result_result", RESULT_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_task_result_item", RESULT_TABLE, type_="foreignkey")
    op.drop_constraint(
        "fk_scene_map_annotation_task_result_batch", RESULT_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_task_result_task", RESULT_TABLE, type_="foreignkey")
    op.drop_constraint(
        "fk_scene_map_annotation_task_assignment_batch", ASSIGNMENT_TABLE, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_annotation_task_assignment_task", ASSIGNMENT_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_batch_task_batch", TASK_TABLE, type_="foreignkey")
    op.drop_constraint(
        "uq_scene_map_annotation_batch_task_batch_sample", TASK_TABLE, type_="unique"
    )
    op.drop_constraint(
        "fk_scene_map_annotation_batch_condition_batch", CONDITION_TABLE, type_="foreignkey"
    )
    op.drop_constraint("fk_scene_map_annotation_batch_project", BATCH_TABLE, type_="foreignkey")
    op.drop_constraint("uq_scene_map_annotation_batch_batch_code", BATCH_TABLE, type_="unique")


def _drop_new_indexes() -> None:
    op.drop_index("ix_scene_map_annotation_task_result_batch_result", table_name=RESULT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_result_task_current", table_name=RESULT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_batch", table_name=ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_task", table_name=ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_batch_task_handler", table_name=TASK_TABLE)
    op.drop_index("ix_scene_map_annotation_batch_task_batch_status", table_name=TASK_TABLE)
    op.drop_index("ix_scene_map_annotation_batch_condition_batch_type", table_name=CONDITION_TABLE)
    op.drop_index("ix_scene_map_annotation_batch_project_created", table_name=BATCH_TABLE)
    op.drop_index("ix_scene_map_annotation_batch_project_status", table_name=BATCH_TABLE)


def _create_old_constraints() -> None:
    op.create_foreign_key(
        "fk_scene_map_batch_project",
        OLD_BATCH_TABLE,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint("uq_scene_map_batch_batch_code", OLD_BATCH_TABLE, ["batch_code"])
    op.create_foreign_key(
        "fk_scene_map_batch_filter_condition_batch",
        OLD_CONDITION_TABLE,
        OLD_BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_batch",
        OLD_TASK_TABLE,
        OLD_BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_annotation_task_batch_sample",
        OLD_TASK_TABLE,
        ["batch_id", "source_sample_id"],
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_assignment_task",
        ASSIGNMENT_TABLE,
        OLD_TASK_TABLE,
        ["task_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_task_assignment_batch",
        ASSIGNMENT_TABLE,
        OLD_BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_record_task",
        OLD_RESULT_TABLE,
        OLD_TASK_TABLE,
        ["task_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_record_batch",
        OLD_RESULT_TABLE,
        OLD_BATCH_TABLE,
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_record_item",
        OLD_RESULT_TABLE,
        "scene_map_project_annotation_item",
        ["item_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_record_result",
        OLD_RESULT_TABLE,
        "scene_map_project_annotation_result_option",
        ["result_option_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def _create_old_indexes() -> None:
    op.create_index("ix_scene_map_batch_project_status", OLD_BATCH_TABLE, ["project_id", "status"])
    op.create_index(
        "ix_scene_map_batch_project_created", OLD_BATCH_TABLE, ["project_id", "created_at"]
    )
    op.create_index(
        "ix_scene_map_batch_filter_condition_batch_type",
        OLD_CONDITION_TABLE,
        ["batch_id", "condition_type", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_annotation_task_batch_status", OLD_TASK_TABLE, ["batch_id", "status"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_handler", OLD_TASK_TABLE, ["current_handler_id", "status"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_task", ASSIGNMENT_TABLE, ["task_id", "operated_at"]
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_batch",
        ASSIGNMENT_TABLE,
        ["batch_id", "operated_at"],
    )
    op.create_index(
        "ix_scene_map_annotation_record_task_current", OLD_RESULT_TABLE, ["task_id", "is_current"]
    )
    op.create_index(
        "ix_scene_map_annotation_record_batch_result", OLD_RESULT_TABLE, ["batch_id", "result_code"]
    )
