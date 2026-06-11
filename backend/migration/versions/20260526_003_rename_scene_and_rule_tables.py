"""rename scene category and standard rule tables

Revision ID: 20260526_003
Revises: 20260526_002
Create Date: 2026-05-26 19:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260526_003"
down_revision: str | None = "20260526_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_PRIMARY = "scene_map_project_scene_category_primary"
OLD_SECONDARY = "scene_map_project_scene_category_secondary"
OLD_TERTIARY = "scene_map_project_scene_category_tertiary"
OLD_RULE = "scene_map_project_standard_rule"
OLD_RULE_VERSION = "scene_map_project_standard_rule_version"
OLD_RULE_ITEM = "scene_map_project_standard_rule_item"

PRIMARY = "scene_map_scene_category_primary"
SECONDARY = "scene_map_scene_category_secondary"
TERTIARY = "scene_map_scene_category_tertiary"
RULE = "scene_map_standard_rule"
RULE_VERSION = "scene_map_standard_rule_version"
RULE_ITEM = "scene_map_standard_rule_item"


def upgrade() -> None:
    _drop_old_constraints()
    _drop_old_indexes()

    op.rename_table(OLD_PRIMARY, PRIMARY)
    op.rename_table(OLD_SECONDARY, SECONDARY)
    op.rename_table(OLD_TERTIARY, TERTIARY)
    op.rename_table(OLD_RULE, RULE)
    op.rename_table(OLD_RULE_VERSION, RULE_VERSION)
    op.rename_table(OLD_RULE_ITEM, RULE_ITEM)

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
            '20260526_003',
            '20260526_002',
            '规范场景信息和标准规则表命名',
            '移除场景信息与标准规则库表名中多余的 project 层级，归口为 scene_category 与 standard_rule 模块实体命名。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    _drop_new_constraints()
    _drop_new_indexes()

    op.rename_table(RULE_ITEM, OLD_RULE_ITEM)
    op.rename_table(RULE_VERSION, OLD_RULE_VERSION)
    op.rename_table(RULE, OLD_RULE)
    op.rename_table(TERTIARY, OLD_TERTIARY)
    op.rename_table(SECONDARY, OLD_SECONDARY)
    op.rename_table(PRIMARY, OLD_PRIMARY)

    _create_old_constraints()
    _create_old_indexes()


def _drop_old_constraints() -> None:
    op.drop_constraint(
        "fk_scene_map_project_standard_rule_item_version", OLD_RULE_ITEM, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_project_standard_rule_item_sort", OLD_RULE_ITEM, type_="unique"
    )
    op.drop_constraint(
        "fk_scene_map_project_standard_rule_current_version", OLD_RULE, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_project_standard_rule_version_rule", OLD_RULE_VERSION, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_project_standard_rule_version_no", OLD_RULE_VERSION, type_="unique"
    )
    op.drop_constraint("fk_scene_map_project_standard_rule_category", OLD_RULE, type_="foreignkey")
    op.drop_constraint("fk_scene_map_project_standard_rule_project", OLD_RULE, type_="foreignkey")
    op.drop_constraint("uq_scene_map_project_standard_rule_project_name", OLD_RULE, type_="unique")
    op.drop_constraint("uq_scene_map_project_standard_rule_rule_code", OLD_RULE, type_="unique")
    op.drop_constraint(
        "fk_scene_map_project_scene_category_tertiary_secondary", OLD_TERTIARY, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_tertiary_parent_name", OLD_TERTIARY, type_="unique"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_tertiary_category_code", OLD_TERTIARY, type_="unique"
    )
    op.drop_constraint(
        "fk_scene_map_project_scene_category_secondary_primary", OLD_SECONDARY, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_secondary_parent_name", OLD_SECONDARY, type_="unique"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_secondary_category_code", OLD_SECONDARY, type_="unique"
    )
    op.drop_constraint(
        "fk_scene_map_project_scene_category_primary_project", OLD_PRIMARY, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_primary_project_name", OLD_PRIMARY, type_="unique"
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_primary_category_code", OLD_PRIMARY, type_="unique"
    )


def _drop_old_indexes() -> None:
    op.drop_index("ix_scene_map_project_standard_rule_item_field", table_name=OLD_RULE_ITEM)
    op.drop_index("ix_scene_map_project_standard_rule_item_version", table_name=OLD_RULE_ITEM)
    op.drop_index("ix_scene_map_project_standard_rule_version_rule", table_name=OLD_RULE_VERSION)
    op.drop_index("ix_scene_map_project_standard_rule_created", table_name=OLD_RULE)
    op.drop_index("ix_scene_map_project_standard_rule_category", table_name=OLD_RULE)
    op.drop_index("ix_scene_map_project_standard_rule_project_status", table_name=OLD_RULE)
    op.drop_index("ix_scene_map_project_scene_category_tertiary_created", table_name=OLD_TERTIARY)
    op.drop_index("ix_scene_map_project_scene_category_tertiary_area", table_name=OLD_TERTIARY)
    op.drop_index(
        "ix_scene_map_project_scene_category_tertiary_parent_sort", table_name=OLD_TERTIARY
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_secondary_parent_created", table_name=OLD_SECONDARY
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_secondary_parent_sort", table_name=OLD_SECONDARY
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_primary_project_created", table_name=OLD_PRIMARY
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_primary_project_sort", table_name=OLD_PRIMARY
    )


def _create_new_constraints() -> None:
    op.create_foreign_key(
        "fk_scene_map_scene_category_primary_project",
        PRIMARY,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_primary_project_name",
        PRIMARY,
        ["project_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_primary_category_code", PRIMARY, ["category_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_scene_category_secondary_primary",
        SECONDARY,
        PRIMARY,
        ["primary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_secondary_parent_name",
        SECONDARY,
        ["primary_category_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_secondary_category_code", SECONDARY, ["category_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_scene_category_tertiary_secondary",
        TERTIARY,
        SECONDARY,
        ["secondary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_tertiary_parent_name",
        TERTIARY,
        ["secondary_category_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_category_tertiary_category_code", TERTIARY, ["category_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_standard_rule_project",
        RULE,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_standard_rule_category",
        RULE,
        TERTIARY,
        ["tertiary_category_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_scene_map_standard_rule_project_name", RULE, ["project_id", "active_rule_name"]
    )
    op.create_unique_constraint("uq_scene_map_standard_rule_rule_code", RULE, ["rule_code"])
    op.create_foreign_key(
        "fk_scene_map_standard_rule_version_rule",
        RULE_VERSION,
        RULE,
        ["rule_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_standard_rule_version_no", RULE_VERSION, ["rule_id", "version_no"]
    )
    op.create_foreign_key(
        "fk_scene_map_standard_rule_current_version",
        RULE,
        RULE_VERSION,
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_scene_map_standard_rule_item_version",
        RULE_ITEM,
        RULE_VERSION,
        ["rule_version_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_standard_rule_item_sort", RULE_ITEM, ["rule_version_id", "sort_order"]
    )


def _create_new_indexes() -> None:
    op.create_index(
        "ix_scene_map_scene_category_primary_project_sort", PRIMARY, ["project_id", "sort_order"]
    )
    op.create_index(
        "ix_scene_map_scene_category_primary_project_created", PRIMARY, ["project_id", "created_at"]
    )
    op.create_index(
        "ix_scene_map_scene_category_secondary_parent_sort",
        SECONDARY,
        ["primary_category_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_scene_category_secondary_parent_created",
        SECONDARY,
        ["primary_category_id", "created_at"],
    )
    op.create_index(
        "ix_scene_map_scene_category_tertiary_parent_sort",
        TERTIARY,
        ["secondary_category_id", "sort_order"],
    )
    op.create_index("ix_scene_map_scene_category_tertiary_area", TERTIARY, ["area"])
    op.create_index("ix_scene_map_scene_category_tertiary_created", TERTIARY, ["created_at"])
    op.create_index("ix_scene_map_standard_rule_project_status", RULE, ["project_id", "status"])
    op.create_index("ix_scene_map_standard_rule_category", RULE, ["tertiary_category_id", "status"])
    op.create_index("ix_scene_map_standard_rule_created", RULE, ["created_at"])
    op.create_index(
        "ix_scene_map_standard_rule_version_rule", RULE_VERSION, ["rule_id", "version_no"]
    )
    op.create_index(
        "ix_scene_map_standard_rule_item_version", RULE_ITEM, ["rule_version_id", "sort_order"]
    )
    op.create_index("ix_scene_map_standard_rule_item_field", RULE_ITEM, ["source_field_name"])


def _drop_new_constraints() -> None:
    op.drop_constraint("fk_scene_map_standard_rule_item_version", RULE_ITEM, type_="foreignkey")
    op.drop_constraint("uq_scene_map_standard_rule_item_sort", RULE_ITEM, type_="unique")
    op.drop_constraint("fk_scene_map_standard_rule_current_version", RULE, type_="foreignkey")
    op.drop_constraint("fk_scene_map_standard_rule_version_rule", RULE_VERSION, type_="foreignkey")
    op.drop_constraint("uq_scene_map_standard_rule_version_no", RULE_VERSION, type_="unique")
    op.drop_constraint("fk_scene_map_standard_rule_category", RULE, type_="foreignkey")
    op.drop_constraint("fk_scene_map_standard_rule_project", RULE, type_="foreignkey")
    op.drop_constraint("uq_scene_map_standard_rule_project_name", RULE, type_="unique")
    op.drop_constraint("uq_scene_map_standard_rule_rule_code", RULE, type_="unique")
    op.drop_constraint(
        "fk_scene_map_scene_category_tertiary_secondary", TERTIARY, type_="foreignkey"
    )
    op.drop_constraint("uq_scene_map_scene_category_tertiary_parent_name", TERTIARY, type_="unique")
    op.drop_constraint(
        "uq_scene_map_scene_category_tertiary_category_code", TERTIARY, type_="unique"
    )
    op.drop_constraint(
        "fk_scene_map_scene_category_secondary_primary", SECONDARY, type_="foreignkey"
    )
    op.drop_constraint(
        "uq_scene_map_scene_category_secondary_parent_name", SECONDARY, type_="unique"
    )
    op.drop_constraint(
        "uq_scene_map_scene_category_secondary_category_code", SECONDARY, type_="unique"
    )
    op.drop_constraint("fk_scene_map_scene_category_primary_project", PRIMARY, type_="foreignkey")
    op.drop_constraint("uq_scene_map_scene_category_primary_project_name", PRIMARY, type_="unique")
    op.drop_constraint("uq_scene_map_scene_category_primary_category_code", PRIMARY, type_="unique")


def _drop_new_indexes() -> None:
    op.drop_index("ix_scene_map_standard_rule_item_field", table_name=RULE_ITEM)
    op.drop_index("ix_scene_map_standard_rule_item_version", table_name=RULE_ITEM)
    op.drop_index("ix_scene_map_standard_rule_version_rule", table_name=RULE_VERSION)
    op.drop_index("ix_scene_map_standard_rule_created", table_name=RULE)
    op.drop_index("ix_scene_map_standard_rule_category", table_name=RULE)
    op.drop_index("ix_scene_map_standard_rule_project_status", table_name=RULE)
    op.drop_index("ix_scene_map_scene_category_tertiary_created", table_name=TERTIARY)
    op.drop_index("ix_scene_map_scene_category_tertiary_area", table_name=TERTIARY)
    op.drop_index("ix_scene_map_scene_category_tertiary_parent_sort", table_name=TERTIARY)
    op.drop_index("ix_scene_map_scene_category_secondary_parent_created", table_name=SECONDARY)
    op.drop_index("ix_scene_map_scene_category_secondary_parent_sort", table_name=SECONDARY)
    op.drop_index("ix_scene_map_scene_category_primary_project_created", table_name=PRIMARY)
    op.drop_index("ix_scene_map_scene_category_primary_project_sort", table_name=PRIMARY)


def _create_old_constraints() -> None:
    op.create_foreign_key(
        "fk_scene_map_project_scene_category_primary_project",
        OLD_PRIMARY,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_primary_project_name",
        OLD_PRIMARY,
        ["project_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_primary_category_code", OLD_PRIMARY, ["category_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_project_scene_category_secondary_primary",
        OLD_SECONDARY,
        OLD_PRIMARY,
        ["primary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_secondary_parent_name",
        OLD_SECONDARY,
        ["primary_category_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_secondary_category_code",
        OLD_SECONDARY,
        ["category_code"],
    )
    op.create_foreign_key(
        "fk_scene_map_project_scene_category_tertiary_secondary",
        OLD_TERTIARY,
        OLD_SECONDARY,
        ["secondary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_tertiary_parent_name",
        OLD_TERTIARY,
        ["secondary_category_id", "active_category_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_tertiary_category_code",
        OLD_TERTIARY,
        ["category_code"],
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_project",
        OLD_RULE,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_category",
        OLD_RULE,
        OLD_TERTIARY,
        ["tertiary_category_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_standard_rule_project_name",
        OLD_RULE,
        ["project_id", "active_rule_name"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_standard_rule_rule_code", OLD_RULE, ["rule_code"]
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_version_rule",
        OLD_RULE_VERSION,
        OLD_RULE,
        ["rule_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_standard_rule_version_no", OLD_RULE_VERSION, ["rule_id", "version_no"]
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_current_version",
        OLD_RULE,
        OLD_RULE_VERSION,
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_item_version",
        OLD_RULE_ITEM,
        OLD_RULE_VERSION,
        ["rule_version_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_standard_rule_item_sort",
        OLD_RULE_ITEM,
        ["rule_version_id", "sort_order"],
    )


def _create_old_indexes() -> None:
    op.create_index(
        "ix_scene_map_project_scene_category_primary_project_sort",
        OLD_PRIMARY,
        ["project_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_primary_project_created",
        OLD_PRIMARY,
        ["project_id", "created_at"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_secondary_parent_sort",
        OLD_SECONDARY,
        ["primary_category_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_secondary_parent_created",
        OLD_SECONDARY,
        ["primary_category_id", "created_at"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_tertiary_parent_sort",
        OLD_TERTIARY,
        ["secondary_category_id", "sort_order"],
    )
    op.create_index("ix_scene_map_project_scene_category_tertiary_area", OLD_TERTIARY, ["area"])
    op.create_index(
        "ix_scene_map_project_scene_category_tertiary_created", OLD_TERTIARY, ["created_at"]
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_project_status", OLD_RULE, ["project_id", "status"]
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_category", OLD_RULE, ["tertiary_category_id", "status"]
    )
    op.create_index("ix_scene_map_project_standard_rule_created", OLD_RULE, ["created_at"])
    op.create_index(
        "ix_scene_map_project_standard_rule_version_rule",
        OLD_RULE_VERSION,
        ["rule_id", "version_no"],
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_item_version",
        OLD_RULE_ITEM,
        ["rule_version_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_item_field", OLD_RULE_ITEM, ["source_field_name"]
    )
