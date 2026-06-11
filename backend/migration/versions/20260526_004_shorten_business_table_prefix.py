"""shorten business table prefix

Revision ID: 20260526_004
Revises: 20260526_003
Create Date: 2026-05-26 19:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260526_004"
down_revision: str | None = "20260526_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


TABLES = [
    ("scene_map_auth_user_snapshot", "scm_auth_user_snapshot"),
    ("scene_map_sys_business_code_sequence", "scm_sys_business_code_sequence"),
    ("scene_map_project", "scm_project"),
    ("scene_map_project_data_source", "scm_project_data_source"),
    ("scene_map_project_display_field", "scm_project_display_field"),
    ("scene_map_project_annotation_item", "scm_project_annotation_item"),
    ("scene_map_project_annotation_result_option", "scm_project_annotation_result_option"),
    ("scene_map_project_data_source_field_snapshot", "scm_project_data_source_field_snapshot"),
    ("scene_map_scene_category_primary", "scm_scene_category_primary"),
    ("scene_map_scene_category_secondary", "scm_scene_category_secondary"),
    ("scene_map_scene_category_tertiary", "scm_scene_category_tertiary"),
    ("scene_map_standard_rule", "scm_standard_rule"),
    ("scene_map_standard_rule_version", "scm_standard_rule_version"),
    ("scene_map_standard_rule_item", "scm_standard_rule_item"),
    ("scene_map_annotation_batch", "scm_annotation_batch"),
    ("scene_map_annotation_batch_condition", "scm_annotation_batch_condition"),
    ("scene_map_annotation_batch_task", "scm_annotation_batch_task"),
    ("scene_map_annotation_task_assignment", "scm_annotation_task_assignment"),
    ("scene_map_annotation_task_result", "scm_annotation_task_result"),
]

UNIQUE_CONSTRAINTS = [
    (
        "scene_map_auth_user_snapshot",
        "uq_scene_map_auth_user_snapshot_uid",
        "scm_auth_user_snapshot",
        "uq_scm_auth_user_snapshot_uid",
        ["provider", "external_uid"],
    ),
    (
        "scene_map_sys_business_code_sequence",
        "uq_scene_map_sys_business_code_sequence_scope",
        "scm_sys_business_code_sequence",
        "uq_scm_sys_business_code_sequence_scope",
        ["scope_type", "scope_date", "parent_code"],
    ),
    (
        "scene_map_project",
        "uq_scene_map_project_project_code",
        "scm_project",
        "uq_scm_project_project_code",
        ["project_code"],
    ),
    (
        "scene_map_project",
        "uq_scene_map_project_active_name",
        "scm_project",
        "uq_scm_project_active_name",
        ["active_project_name"],
    ),
    (
        "scene_map_project_data_source",
        "uq_scene_map_project_data_source_project",
        "scm_project_data_source",
        "uq_scm_project_data_source_project",
        ["project_id"],
    ),
    (
        "scene_map_project_display_field",
        "uq_scene_map_project_display_field_project_field",
        "scm_project_display_field",
        "uq_scm_project_display_field_project_field",
        ["project_id", "source_field_name"],
    ),
    (
        "scene_map_project_annotation_item",
        "uq_scene_map_project_annotation_item_project_field",
        "scm_project_annotation_item",
        "uq_scm_project_annotation_item_project_field",
        ["project_id", "source_field_name"],
    ),
    (
        "scene_map_project_annotation_result_option",
        "uq_scene_map_project_annotation_result_option_project_code",
        "scm_project_annotation_result_option",
        "uq_scm_project_annotation_result_option_project_code",
        ["project_id", "result_code"],
    ),
    (
        "scene_map_project_annotation_result_option",
        "uq_scene_map_project_annotation_result_option_project_name",
        "scm_project_annotation_result_option",
        "uq_scm_project_annotation_result_option_project_name",
        ["project_id", "result_name"],
    ),
    (
        "scene_map_project_data_source_field_snapshot",
        "uq_scene_map_project_data_source_field_snapshot_field",
        "scm_project_data_source_field_snapshot",
        "uq_scm_project_data_source_field_snapshot_field",
        ["data_source_id", "source_field_name"],
    ),
    (
        "scene_map_scene_category_primary",
        "uq_scene_map_scene_category_primary_project_name",
        "scm_scene_category_primary",
        "uq_scm_scene_category_primary_project_name",
        ["project_id", "active_category_name"],
    ),
    (
        "scene_map_scene_category_primary",
        "uq_scene_map_scene_category_primary_category_code",
        "scm_scene_category_primary",
        "uq_scm_scene_category_primary_category_code",
        ["category_code"],
    ),
    (
        "scene_map_scene_category_secondary",
        "uq_scene_map_scene_category_secondary_parent_name",
        "scm_scene_category_secondary",
        "uq_scm_scene_category_secondary_parent_name",
        ["primary_category_id", "active_category_name"],
    ),
    (
        "scene_map_scene_category_secondary",
        "uq_scene_map_scene_category_secondary_category_code",
        "scm_scene_category_secondary",
        "uq_scm_scene_category_secondary_category_code",
        ["category_code"],
    ),
    (
        "scene_map_scene_category_tertiary",
        "uq_scene_map_scene_category_tertiary_parent_name",
        "scm_scene_category_tertiary",
        "uq_scm_scene_category_tertiary_parent_name",
        ["secondary_category_id", "active_category_name"],
    ),
    (
        "scene_map_scene_category_tertiary",
        "uq_scene_map_scene_category_tertiary_category_code",
        "scm_scene_category_tertiary",
        "uq_scm_scene_category_tertiary_category_code",
        ["category_code"],
    ),
    (
        "scene_map_standard_rule",
        "uq_scene_map_standard_rule_project_name",
        "scm_standard_rule",
        "uq_scm_standard_rule_project_name",
        ["project_id", "active_rule_name"],
    ),
    (
        "scene_map_standard_rule",
        "uq_scene_map_standard_rule_rule_code",
        "scm_standard_rule",
        "uq_scm_standard_rule_rule_code",
        ["rule_code"],
    ),
    (
        "scene_map_standard_rule_version",
        "uq_scene_map_standard_rule_version_no",
        "scm_standard_rule_version",
        "uq_scm_standard_rule_version_no",
        ["rule_id", "version_no"],
    ),
    (
        "scene_map_standard_rule_item",
        "uq_scene_map_standard_rule_item_sort",
        "scm_standard_rule_item",
        "uq_scm_standard_rule_item_sort",
        ["rule_version_id", "sort_order"],
    ),
    (
        "scene_map_annotation_batch",
        "uq_scene_map_annotation_batch_batch_code",
        "scm_annotation_batch",
        "uq_scm_annotation_batch_batch_code",
        ["batch_code"],
    ),
    (
        "scene_map_annotation_batch_task",
        "uq_scene_map_annotation_batch_task_batch_sample",
        "scm_annotation_batch_task",
        "uq_scm_annotation_batch_task_batch_sample",
        ["batch_id", "source_sample_id"],
    ),
]

INDEXES = [
    (
        "scene_map_auth_user_snapshot",
        "ix_scene_map_auth_user_snapshot_provider_name",
        "scm_auth_user_snapshot",
        "ix_scm_auth_user_snapshot_provider_name",
        ["provider", "display_name"],
    ),
    (
        "scene_map_sys_business_code_sequence",
        "ix_scene_map_sys_business_code_sequence_scope",
        "scm_sys_business_code_sequence",
        "ix_scm_sys_business_code_sequence_scope",
        ["scope_type", "scope_date"],
    ),
    (
        "scene_map_project",
        "ix_scene_map_project_status_owner",
        "scm_project",
        "ix_scm_project_status_owner",
        ["status", "owner_name"],
    ),
    (
        "scene_map_project",
        "ix_scene_map_project_created_by_id",
        "scm_project",
        "ix_scm_project_created_by_id",
        ["created_by_id"],
    ),
    (
        "scene_map_project",
        "ix_scene_map_project_updated_by_id",
        "scm_project",
        "ix_scm_project_updated_by_id",
        ["updated_by_id"],
    ),
    (
        "scene_map_project_data_source",
        "ix_scene_map_project_data_source_type_name",
        "scm_project_data_source",
        "ix_scm_project_data_source_type_name",
        ["source_type", "source_name"],
    ),
    (
        "scene_map_project_display_field",
        "ix_scene_map_project_display_field_project_sort",
        "scm_project_display_field",
        "ix_scm_project_display_field_project_sort",
        ["project_id", "sort_order"],
    ),
    (
        "scene_map_project_display_field",
        "ix_scene_map_project_display_field_data_source",
        "scm_project_display_field",
        "ix_scm_project_display_field_data_source",
        ["data_source_id"],
    ),
    (
        "scene_map_project_annotation_item",
        "ix_scene_map_project_annotation_item_project_sort",
        "scm_project_annotation_item",
        "ix_scm_project_annotation_item_project_sort",
        ["project_id", "sort_order"],
    ),
    (
        "scene_map_project_annotation_item",
        "ix_scene_map_project_annotation_item_data_source",
        "scm_project_annotation_item",
        "ix_scm_project_annotation_item_data_source",
        ["data_source_id"],
    ),
    (
        "scene_map_project_annotation_result_option",
        "ix_scene_map_project_annotation_result_option_project_sort",
        "scm_project_annotation_result_option",
        "ix_scm_project_annotation_result_option_project_sort",
        ["project_id", "sort_order"],
    ),
    (
        "scene_map_project_data_source_field_snapshot",
        "ix_scene_map_project_data_source_field_snapshot_project_sort",
        "scm_project_data_source_field_snapshot",
        "ix_scm_project_data_source_field_snapshot_project_sort",
        ["project_id", "data_source_id", "sort_order"],
    ),
    (
        "scene_map_scene_category_primary",
        "ix_scene_map_scene_category_primary_project_sort",
        "scm_scene_category_primary",
        "ix_scm_scene_category_primary_project_sort",
        ["project_id", "sort_order"],
    ),
    (
        "scene_map_scene_category_primary",
        "ix_scene_map_scene_category_primary_project_created",
        "scm_scene_category_primary",
        "ix_scm_scene_category_primary_project_created",
        ["project_id", "created_at"],
    ),
    (
        "scene_map_scene_category_secondary",
        "ix_scene_map_scene_category_secondary_parent_sort",
        "scm_scene_category_secondary",
        "ix_scm_scene_category_secondary_parent_sort",
        ["primary_category_id", "sort_order"],
    ),
    (
        "scene_map_scene_category_secondary",
        "ix_scene_map_scene_category_secondary_parent_created",
        "scm_scene_category_secondary",
        "ix_scm_scene_category_secondary_parent_created",
        ["primary_category_id", "created_at"],
    ),
    (
        "scene_map_scene_category_tertiary",
        "ix_scene_map_scene_category_tertiary_parent_sort",
        "scm_scene_category_tertiary",
        "ix_scm_scene_category_tertiary_parent_sort",
        ["secondary_category_id", "sort_order"],
    ),
    (
        "scene_map_scene_category_tertiary",
        "ix_scene_map_scene_category_tertiary_area",
        "scm_scene_category_tertiary",
        "ix_scm_scene_category_tertiary_area",
        ["area"],
    ),
    (
        "scene_map_scene_category_tertiary",
        "ix_scene_map_scene_category_tertiary_created",
        "scm_scene_category_tertiary",
        "ix_scm_scene_category_tertiary_created",
        ["created_at"],
    ),
    (
        "scene_map_standard_rule",
        "ix_scene_map_standard_rule_project_status",
        "scm_standard_rule",
        "ix_scm_standard_rule_project_status",
        ["project_id", "status"],
    ),
    (
        "scene_map_standard_rule",
        "ix_scene_map_standard_rule_category",
        "scm_standard_rule",
        "ix_scm_standard_rule_category",
        ["tertiary_category_id", "status"],
    ),
    (
        "scene_map_standard_rule",
        "ix_scene_map_standard_rule_created",
        "scm_standard_rule",
        "ix_scm_standard_rule_created",
        ["created_at"],
    ),
    (
        "scene_map_standard_rule_version",
        "ix_scene_map_standard_rule_version_rule",
        "scm_standard_rule_version",
        "ix_scm_standard_rule_version_rule",
        ["rule_id", "version_no"],
    ),
    (
        "scene_map_standard_rule_item",
        "ix_scene_map_standard_rule_item_version",
        "scm_standard_rule_item",
        "ix_scm_standard_rule_item_version",
        ["rule_version_id", "sort_order"],
    ),
    (
        "scene_map_standard_rule_item",
        "ix_scene_map_standard_rule_item_field",
        "scm_standard_rule_item",
        "ix_scm_standard_rule_item_field",
        ["source_field_name"],
    ),
    (
        "scene_map_annotation_batch",
        "ix_scene_map_annotation_batch_project_status",
        "scm_annotation_batch",
        "ix_scm_annotation_batch_project_status",
        ["project_id", "status"],
    ),
    (
        "scene_map_annotation_batch",
        "ix_scene_map_annotation_batch_project_created",
        "scm_annotation_batch",
        "ix_scm_annotation_batch_project_created",
        ["project_id", "created_at"],
    ),
    (
        "scene_map_annotation_batch_condition",
        "ix_scene_map_annotation_batch_condition_batch_type",
        "scm_annotation_batch_condition",
        "ix_scm_annotation_batch_condition_batch_type",
        ["batch_id", "condition_type", "sort_order"],
    ),
    (
        "scene_map_annotation_batch_task",
        "ix_scene_map_annotation_batch_task_batch_status",
        "scm_annotation_batch_task",
        "ix_scm_annotation_batch_task_batch_status",
        ["batch_id", "status"],
    ),
    (
        "scene_map_annotation_batch_task",
        "ix_scene_map_annotation_batch_task_handler",
        "scm_annotation_batch_task",
        "ix_scm_annotation_batch_task_handler",
        ["current_handler_id", "status"],
    ),
    (
        "scene_map_annotation_task_assignment",
        "ix_scene_map_annotation_task_assignment_task",
        "scm_annotation_task_assignment",
        "ix_scm_annotation_task_assignment_task",
        ["task_id", "operated_at"],
    ),
    (
        "scene_map_annotation_task_assignment",
        "ix_scene_map_annotation_task_assignment_batch",
        "scm_annotation_task_assignment",
        "ix_scm_annotation_task_assignment_batch",
        ["batch_id", "operated_at"],
    ),
    (
        "scene_map_annotation_task_result",
        "ix_scene_map_annotation_task_result_task_current",
        "scm_annotation_task_result",
        "ix_scm_annotation_task_result_task_current",
        ["task_id", "is_current"],
    ),
    (
        "scene_map_annotation_task_result",
        "ix_scene_map_annotation_task_result_batch_result",
        "scm_annotation_task_result",
        "ix_scm_annotation_task_result_batch_result",
        ["batch_id", "result_code"],
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_item",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_item",
        ["item_id"],
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_result",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_result",
        ["result_option_id"],
    ),
    (
        "scene_map_standard_rule",
        "fk_scene_map_standard_rule_current_version",
        "scm_standard_rule",
        "fk_scm_standard_rule_current_version",
        ["current_version_id"],
    ),
]

FOREIGN_KEYS = [
    (
        "scene_map_project_data_source",
        "fk_scene_map_project_data_source_project",
        "scm_project_data_source",
        "fk_scm_project_data_source_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_display_field",
        "fk_scene_map_project_display_field_project",
        "scm_project_display_field",
        "fk_scm_project_display_field_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_display_field",
        "fk_scene_map_project_display_field_data_source",
        "scm_project_display_field",
        "fk_scm_project_display_field_data_source",
        "scene_map_project_data_source",
        "scm_project_data_source",
        ["data_source_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_annotation_item",
        "fk_scene_map_project_annotation_item_project",
        "scm_project_annotation_item",
        "fk_scm_project_annotation_item_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_annotation_item",
        "fk_scene_map_project_annotation_item_data_source",
        "scm_project_annotation_item",
        "fk_scm_project_annotation_item_data_source",
        "scene_map_project_data_source",
        "scm_project_data_source",
        ["data_source_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_annotation_result_option",
        "fk_scene_map_project_annotation_result_option_project",
        "scm_project_annotation_result_option",
        "fk_scm_project_annotation_result_option_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_data_source_field_snapshot",
        "fk_scene_map_project_data_source_field_snapshot_project",
        "scm_project_data_source_field_snapshot",
        "fk_scm_project_data_source_field_snapshot_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_project_data_source_field_snapshot",
        "fk_scene_map_project_data_source_field_snapshot_data_source",
        "scm_project_data_source_field_snapshot",
        "fk_scm_project_data_source_field_snapshot_data_source",
        "scene_map_project_data_source",
        "scm_project_data_source",
        ["data_source_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_scene_category_primary",
        "fk_scene_map_scene_category_primary_project",
        "scm_scene_category_primary",
        "fk_scm_scene_category_primary_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_scene_category_secondary",
        "fk_scene_map_scene_category_secondary_primary",
        "scm_scene_category_secondary",
        "fk_scm_scene_category_secondary_primary",
        "scene_map_scene_category_primary",
        "scm_scene_category_primary",
        ["primary_category_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_scene_category_tertiary",
        "fk_scene_map_scene_category_tertiary_secondary",
        "scm_scene_category_tertiary",
        "fk_scm_scene_category_tertiary_secondary",
        "scene_map_scene_category_secondary",
        "scm_scene_category_secondary",
        ["secondary_category_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_standard_rule",
        "fk_scene_map_standard_rule_project",
        "scm_standard_rule",
        "fk_scm_standard_rule_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_standard_rule",
        "fk_scene_map_standard_rule_category",
        "scm_standard_rule",
        "fk_scm_standard_rule_category",
        "scene_map_scene_category_tertiary",
        "scm_scene_category_tertiary",
        ["tertiary_category_id"],
        ["id"],
        "RESTRICT",
    ),
    (
        "scene_map_standard_rule_version",
        "fk_scene_map_standard_rule_version_rule",
        "scm_standard_rule_version",
        "fk_scm_standard_rule_version_rule",
        "scene_map_standard_rule",
        "scm_standard_rule",
        ["rule_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_standard_rule",
        "fk_scene_map_standard_rule_current_version",
        "scm_standard_rule",
        "fk_scm_standard_rule_current_version",
        "scene_map_standard_rule_version",
        "scm_standard_rule_version",
        ["current_version_id"],
        ["id"],
        "SET NULL",
    ),
    (
        "scene_map_standard_rule_item",
        "fk_scene_map_standard_rule_item_version",
        "scm_standard_rule_item",
        "fk_scm_standard_rule_item_version",
        "scene_map_standard_rule_version",
        "scm_standard_rule_version",
        ["rule_version_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_batch",
        "fk_scene_map_annotation_batch_project",
        "scm_annotation_batch",
        "fk_scm_annotation_batch_project",
        "scene_map_project",
        "scm_project",
        ["project_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_batch_condition",
        "fk_scene_map_annotation_batch_condition_batch",
        "scm_annotation_batch_condition",
        "fk_scm_annotation_batch_condition_batch",
        "scene_map_annotation_batch",
        "scm_annotation_batch",
        ["batch_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_batch_task",
        "fk_scene_map_annotation_batch_task_batch",
        "scm_annotation_batch_task",
        "fk_scm_annotation_batch_task_batch",
        "scene_map_annotation_batch",
        "scm_annotation_batch",
        ["batch_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_task_assignment",
        "fk_scene_map_annotation_task_assignment_task",
        "scm_annotation_task_assignment",
        "fk_scm_annotation_task_assignment_task",
        "scene_map_annotation_batch_task",
        "scm_annotation_batch_task",
        ["task_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_task_assignment",
        "fk_scene_map_annotation_task_assignment_batch",
        "scm_annotation_task_assignment",
        "fk_scm_annotation_task_assignment_batch",
        "scene_map_annotation_batch",
        "scm_annotation_batch",
        ["batch_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_task",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_task",
        "scene_map_annotation_batch_task",
        "scm_annotation_batch_task",
        ["task_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_batch",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_batch",
        "scene_map_annotation_batch",
        "scm_annotation_batch",
        ["batch_id"],
        ["id"],
        "CASCADE",
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_item",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_item",
        "scene_map_project_annotation_item",
        "scm_project_annotation_item",
        ["item_id"],
        ["id"],
        "RESTRICT",
    ),
    (
        "scene_map_annotation_task_result",
        "fk_scene_map_annotation_task_result_result",
        "scm_annotation_task_result",
        "fk_scm_annotation_task_result_result",
        "scene_map_project_annotation_result_option",
        "scm_project_annotation_result_option",
        ["result_option_id"],
        ["id"],
        "RESTRICT",
    ),
]


def upgrade() -> None:
    _drop_constraints(old=True)
    _drop_indexes(old=True)
    for old_table, new_table in TABLES:
        op.rename_table(old_table, new_table)
    _create_constraints(new=True)
    _create_indexes(new=True)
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
            '20260526_004',
            '20260526_003',
            '缩短业务表前缀',
            '将 scene_map_* 业务和平台内表统一重命名为 scm_*，并同步外键、唯一约束与索引命名。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    _drop_constraints(old=False)
    _drop_indexes(old=False)
    for old_table, new_table in reversed(TABLES):
        op.rename_table(new_table, old_table)
    _create_constraints(new=False)
    _create_indexes(new=False)


def _drop_constraints(*, old: bool) -> None:
    for (
        old_table,
        old_name,
        new_table,
        new_name,
        _old_ref,
        _new_ref,
        _cols,
        _ref_cols,
        _ondelete,
    ) in reversed(FOREIGN_KEYS):
        op.drop_constraint(
            old_name if old else new_name, old_table if old else new_table, type_="foreignkey"
        )
    for old_table, old_name, new_table, new_name, _cols in UNIQUE_CONSTRAINTS:
        op.drop_constraint(
            old_name if old else new_name, old_table if old else new_table, type_="unique"
        )


def _drop_indexes(*, old: bool) -> None:
    for old_table, old_name, new_table, new_name, _cols in INDEXES:
        op.drop_index(old_name if old else new_name, table_name=old_table if old else new_table)


def _create_constraints(*, new: bool) -> None:
    for old_table, old_name, new_table, new_name, cols in UNIQUE_CONSTRAINTS:
        op.create_unique_constraint(
            new_name if new else old_name, new_table if new else old_table, cols
        )
    for (
        old_table,
        old_name,
        new_table,
        new_name,
        old_ref,
        new_ref,
        cols,
        ref_cols,
        ondelete,
    ) in FOREIGN_KEYS:
        op.create_foreign_key(
            new_name if new else old_name,
            new_table if new else old_table,
            new_ref if new else old_ref,
            cols,
            ref_cols,
            ondelete=ondelete,
        )


def _create_indexes(*, new: bool) -> None:
    for old_table, old_name, new_table, new_name, cols in INDEXES:
        op.create_index(new_name if new else old_name, new_table if new else old_table, cols)
