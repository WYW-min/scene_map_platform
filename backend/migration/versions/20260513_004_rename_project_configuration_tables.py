"""rename project configuration tables

Revision ID: 20260513_004
Revises: 20260513_003
Create Date: 2026-05-13 17:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260513_004"
down_revision: str | None = "20260513_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _rename_index(table_name: str, old_name: str, new_name: str) -> None:
    op.execute(f"ALTER TABLE `{table_name}` RENAME INDEX `{old_name}` TO `{new_name}`")


def _drop_old_foreign_keys() -> None:
    op.drop_constraint(
        "fk_scene_map_data_source_project", "scene_map_data_source", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_display_field_project",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_display_field_data_source",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_annotation_item_project",
        "scene_map_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_annotation_item_data_source",
        "scene_map_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_result_option_project",
        "scene_map_annotation_result_option",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_source_field_snapshot_project",
        "scene_map_data_source_field_snapshot",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_source_field_snapshot_data_source",
        "scene_map_data_source_field_snapshot",
        type_="foreignkey",
    )


def _drop_new_foreign_keys() -> None:
    op.drop_constraint(
        "fk_scene_map_project_data_source_project",
        "scene_map_project_data_source",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_display_field_project",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_display_field_data_source",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_annotation_item_project",
        "scene_map_project_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_annotation_item_data_source",
        "scene_map_project_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_annotation_result_option_project",
        "scene_map_project_annotation_result_option",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_data_source_field_snapshot_project",
        "scene_map_project_data_source_field_snapshot",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_project_data_source_field_snapshot_data_source",
        "scene_map_project_data_source_field_snapshot",
        type_="foreignkey",
    )


def _create_new_foreign_keys() -> None:
    op.create_foreign_key(
        "fk_scene_map_project_data_source_project",
        "scene_map_project_data_source",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_display_field_project",
        "scene_map_project_display_field",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_display_field_data_source",
        "scene_map_project_display_field",
        "scene_map_project_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_annotation_item_project",
        "scene_map_project_annotation_item",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_annotation_item_data_source",
        "scene_map_project_annotation_item",
        "scene_map_project_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_annotation_result_option_project",
        "scene_map_project_annotation_result_option",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_data_source_field_snapshot_project",
        "scene_map_project_data_source_field_snapshot",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_data_source_field_snapshot_data_source",
        "scene_map_project_data_source_field_snapshot",
        "scene_map_project_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )


def _create_old_foreign_keys() -> None:
    op.create_foreign_key(
        "fk_scene_map_data_source_project",
        "scene_map_data_source",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_display_field_project",
        "scene_map_project_display_field",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_display_field_data_source",
        "scene_map_project_display_field",
        "scene_map_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_item_project",
        "scene_map_annotation_item",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_annotation_item_data_source",
        "scene_map_annotation_item",
        "scene_map_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_result_option_project",
        "scene_map_annotation_result_option",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_source_field_snapshot_project",
        "scene_map_data_source_field_snapshot",
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_source_field_snapshot_data_source",
        "scene_map_data_source_field_snapshot",
        "scene_map_data_source",
        ["data_source_id"],
        ["id"],
        ondelete="CASCADE",
    )


def _rename_tables_to_new_names() -> None:
    op.rename_table("scene_map_data_source", "scene_map_project_data_source")
    op.rename_table("scene_map_annotation_item", "scene_map_project_annotation_item")
    op.rename_table(
        "scene_map_annotation_result_option",
        "scene_map_project_annotation_result_option",
    )
    op.rename_table(
        "scene_map_data_source_field_snapshot",
        "scene_map_project_data_source_field_snapshot",
    )


def _rename_tables_to_old_names() -> None:
    op.rename_table("scene_map_project_data_source", "scene_map_data_source")
    op.rename_table("scene_map_project_annotation_item", "scene_map_annotation_item")
    op.rename_table(
        "scene_map_project_annotation_result_option",
        "scene_map_annotation_result_option",
    )
    op.rename_table(
        "scene_map_project_data_source_field_snapshot",
        "scene_map_data_source_field_snapshot",
    )


def _rename_indexes_to_new_names() -> None:
    _rename_index(
        "scene_map_project_data_source",
        "uq_scene_map_data_source_project",
        "uq_scene_map_project_data_source_project",
    )
    _rename_index(
        "scene_map_project_data_source",
        "ix_scene_map_data_source_type_name",
        "ix_scene_map_project_data_source_type_name",
    )
    _rename_index(
        "scene_map_project_display_field",
        "uq_scene_map_display_field_project_field",
        "uq_scene_map_project_display_field_project_field",
    )
    _rename_index(
        "scene_map_project_display_field",
        "ix_scene_map_display_field_project_sort",
        "ix_scene_map_project_display_field_project_sort",
    )
    _rename_index(
        "scene_map_project_display_field",
        "ix_scene_map_display_field_data_source",
        "ix_scene_map_project_display_field_data_source",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "uq_scene_map_annotation_item_project_field",
        "uq_scene_map_project_annotation_item_project_field",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "ix_scene_map_annotation_item_project_sort",
        "ix_scene_map_project_annotation_item_project_sort",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "ix_scene_map_annotation_item_data_source",
        "ix_scene_map_project_annotation_item_data_source",
    )
    _rename_index(
        "scene_map_project_annotation_result_option",
        "uq_scene_map_result_project_code",
        "uq_scene_map_project_annotation_result_option_project_code",
    )
    _rename_index(
        "scene_map_project_annotation_result_option",
        "ix_scene_map_result_project_sort",
        "ix_scene_map_project_annotation_result_option_project_sort",
    )
    _rename_index(
        "scene_map_project_data_source_field_snapshot",
        "uq_scene_map_source_field_snapshot_field",
        "uq_scene_map_project_data_source_field_snapshot_field",
    )
    _rename_index(
        "scene_map_project_data_source_field_snapshot",
        "ix_scene_map_source_field_snapshot_project_sort",
        "ix_scene_map_project_data_source_field_snapshot_project_sort",
    )


def _rename_indexes_to_old_names() -> None:
    _rename_index(
        "scene_map_project_data_source",
        "uq_scene_map_project_data_source_project",
        "uq_scene_map_data_source_project",
    )
    _rename_index(
        "scene_map_project_data_source",
        "ix_scene_map_project_data_source_type_name",
        "ix_scene_map_data_source_type_name",
    )
    _rename_index(
        "scene_map_project_display_field",
        "uq_scene_map_project_display_field_project_field",
        "uq_scene_map_display_field_project_field",
    )
    _rename_index(
        "scene_map_project_display_field",
        "ix_scene_map_project_display_field_project_sort",
        "ix_scene_map_display_field_project_sort",
    )
    _rename_index(
        "scene_map_project_display_field",
        "ix_scene_map_project_display_field_data_source",
        "ix_scene_map_display_field_data_source",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "uq_scene_map_project_annotation_item_project_field",
        "uq_scene_map_annotation_item_project_field",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "ix_scene_map_project_annotation_item_project_sort",
        "ix_scene_map_annotation_item_project_sort",
    )
    _rename_index(
        "scene_map_project_annotation_item",
        "ix_scene_map_project_annotation_item_data_source",
        "ix_scene_map_annotation_item_data_source",
    )
    _rename_index(
        "scene_map_project_annotation_result_option",
        "uq_scene_map_project_annotation_result_option_project_code",
        "uq_scene_map_result_project_code",
    )
    _rename_index(
        "scene_map_project_annotation_result_option",
        "ix_scene_map_project_annotation_result_option_project_sort",
        "ix_scene_map_result_project_sort",
    )
    _rename_index(
        "scene_map_project_data_source_field_snapshot",
        "uq_scene_map_project_data_source_field_snapshot_field",
        "uq_scene_map_source_field_snapshot_field",
    )
    _rename_index(
        "scene_map_project_data_source_field_snapshot",
        "ix_scene_map_project_data_source_field_snapshot_project_sort",
        "ix_scene_map_source_field_snapshot_project_sort",
    )


def upgrade() -> None:
    _drop_old_foreign_keys()
    _rename_tables_to_new_names()
    _rename_indexes_to_new_names()
    _create_new_foreign_keys()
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
            '20260513_004',
            '20260513_003',
            '统一项目配置表命名',
            '按 scene_map_<父对象>_<子对象> 规则重命名项目数据源、字段快照、标注项和标注结果配置表，并同步索引与外键命名。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260513_004'")
    _drop_new_foreign_keys()
    _rename_indexes_to_old_names()
    _rename_tables_to_old_names()
    _create_old_foreign_keys()
