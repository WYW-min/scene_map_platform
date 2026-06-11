"""add data source field snapshot

Revision ID: 20260513_002
Revises: 20260513_001
Create Date: 2026-05-13 16:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260513_002"
down_revision: str | None = "20260513_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _set_table_comment(table_name: str, comment: str) -> None:
    op.execute(f"ALTER TABLE `{table_name}` COMMENT = '{comment}'")


def _set_column_comment(
    table_name: str,
    column_name: str,
    existing_type: sa.TypeEngine,
    comment: str,
) -> None:
    op.alter_column(
        table_name,
        column_name,
        existing_type=existing_type,
        existing_nullable=False,
        comment=comment,
    )


def _set_existing_table_comments() -> None:
    _set_table_comment("scene_map_project", "项目信息主表")
    _set_table_comment("scene_map_data_source", "项目依赖数据源配置表")
    _set_table_comment("scene_map_project_display_field", "项目任务列表展示字段配置表")
    _set_table_comment("scene_map_annotation_item", "项目标注项字段配置表")
    _set_table_comment("scene_map_annotation_result_option", "项目标注结果选项配置表")


def _set_existing_column_comments() -> None:
    _set_column_comment("scene_map_project", "project_code", sa.String(length=64), "项目编码")
    _set_column_comment("scene_map_project", "project_name", sa.String(length=80), "项目名称")
    _set_column_comment("scene_map_project", "owner_id", sa.String(length=128), "项目负责人ID")
    _set_column_comment("scene_map_project", "owner_name", sa.String(length=80), "项目负责人姓名")
    _set_column_comment("scene_map_project", "start_date", sa.Date(), "项目开始日期")
    _set_column_comment("scene_map_project", "end_date", sa.Date(), "项目结束日期")
    _set_column_comment("scene_map_project", "description", sa.Text(), "项目描述")
    _set_column_comment("scene_map_project", "status", sa.String(length=32), "项目状态")
    _set_column_comment("scene_map_project", "is_deleted", sa.Boolean(), "软删除标识")
    _set_column_comment("scene_map_project", "created_by", sa.String(length=80), "创建人")
    _set_column_comment("scene_map_project", "created_at", sa.DateTime(), "创建时间")
    _set_column_comment("scene_map_project", "updated_by", sa.String(length=80), "更新人")
    _set_column_comment("scene_map_project", "updated_at", sa.DateTime(), "更新时间")

    _set_column_comment("scene_map_data_source", "project_id", sa.Integer(), "关联项目ID")
    _set_column_comment("scene_map_data_source", "source_type", sa.String(length=32), "数据源类型")
    _set_column_comment("scene_map_data_source", "source_name", sa.String(length=120), "数据源名称")
    _set_column_comment(
        "scene_map_data_source", "source_table", sa.String(length=160), "外部数据源表名"
    )
    _set_column_comment("scene_map_data_source", "description", sa.Text(), "数据源表描述")
    _set_column_comment("scene_map_data_source", "is_deleted", sa.Boolean(), "软删除标识")
    _set_column_comment("scene_map_data_source", "created_at", sa.DateTime(), "创建时间")
    _set_column_comment("scene_map_data_source", "updated_at", sa.DateTime(), "更新时间")

    _set_column_comment("scene_map_project_display_field", "project_id", sa.Integer(), "关联项目ID")
    _set_column_comment(
        "scene_map_project_display_field",
        "data_source_id",
        sa.Integer(),
        "关联数据源配置ID",
    )
    _set_column_comment(
        "scene_map_project_display_field",
        "source_field_name",
        sa.String(length=120),
        "外部数据源字段名",
    )
    _set_column_comment(
        "scene_map_project_display_field", "field_type", sa.String(length=64), "字段类型"
    )
    _set_column_comment(
        "scene_map_project_display_field",
        "display_alias",
        sa.String(length=120),
        "任务列表展示别名",
    )
    _set_column_comment("scene_map_project_display_field", "sort_order", sa.Integer(), "排序号")
    _set_column_comment("scene_map_project_display_field", "is_deleted", sa.Boolean(), "软删除标识")
    _set_column_comment("scene_map_project_display_field", "created_at", sa.DateTime(), "创建时间")
    _set_column_comment("scene_map_project_display_field", "updated_at", sa.DateTime(), "更新时间")

    _set_column_comment("scene_map_annotation_item", "project_id", sa.Integer(), "关联项目ID")
    _set_column_comment(
        "scene_map_annotation_item", "data_source_id", sa.Integer(), "关联数据源配置ID"
    )
    _set_column_comment(
        "scene_map_annotation_item",
        "source_field_name",
        sa.String(length=120),
        "外部数据源字段名",
    )
    _set_column_comment("scene_map_annotation_item", "field_type", sa.String(length=64), "字段类型")
    _set_column_comment(
        "scene_map_annotation_item",
        "item_alias",
        sa.String(length=120),
        "标注弹窗展示名称",
    )
    _set_column_comment("scene_map_annotation_item", "sort_order", sa.Integer(), "排序号")
    _set_column_comment("scene_map_annotation_item", "is_deleted", sa.Boolean(), "软删除标识")
    _set_column_comment("scene_map_annotation_item", "created_at", sa.DateTime(), "创建时间")
    _set_column_comment("scene_map_annotation_item", "updated_at", sa.DateTime(), "更新时间")

    _set_column_comment(
        "scene_map_annotation_result_option",
        "project_id",
        sa.Integer(),
        "关联项目ID",
    )
    _set_column_comment(
        "scene_map_annotation_result_option",
        "result_name",
        sa.String(length=80),
        "标注结果名称",
    )
    _set_column_comment(
        "scene_map_annotation_result_option",
        "result_code",
        sa.String(length=80),
        "标注结果编码",
    )
    _set_column_comment("scene_map_annotation_result_option", "sort_order", sa.Integer(), "排序号")
    _set_column_comment(
        "scene_map_annotation_result_option", "is_deleted", sa.Boolean(), "软删除标识"
    )
    _set_column_comment(
        "scene_map_annotation_result_option", "created_at", sa.DateTime(), "创建时间"
    )
    _set_column_comment(
        "scene_map_annotation_result_option", "updated_at", sa.DateTime(), "更新时间"
    )


def upgrade() -> None:
    op.create_table(
        "scene_map_data_source_field_snapshot",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("data_source_id", sa.Integer(), nullable=False, comment="关联数据源配置ID"),
        sa.Column(
            "source_field_name", sa.String(length=120), nullable=False, comment="外部数据源字段名"
        ),
        sa.Column("field_type", sa.String(length=64), nullable=False, comment="字段类型"),
        sa.Column(
            "default_label", sa.String(length=120), nullable=False, comment="字段默认展示别名"
        ),
        sa.Column(
            "source_comment", sa.String(length=500), nullable=False, comment="外部字段原始描述"
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="外部字段顺序"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["scene_map_data_source.id"],
            name="fk_scene_map_source_field_snapshot_data_source",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["scene_map_project.id"],
            name="fk_scene_map_source_field_snapshot_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "data_source_id",
            "source_field_name",
            name="uq_scene_map_source_field_snapshot_field",
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目依赖数据源字段元信息快照表",
    )
    op.create_index(
        "ix_scene_map_source_field_snapshot_project_sort",
        "scene_map_data_source_field_snapshot",
        ["project_id", "data_source_id", "sort_order"],
    )

    op.create_index(
        "ix_scene_map_display_field_data_source",
        "scene_map_project_display_field",
        ["data_source_id"],
    )
    op.create_index(
        "ix_scene_map_annotation_item_data_source",
        "scene_map_annotation_item",
        ["data_source_id"],
    )

    _set_existing_table_comments()
    _set_existing_column_comments()

    op.execute(
        """
        DELETE FROM scene_map_project_display_field
        WHERE project_id NOT IN (SELECT id FROM scene_map_project)
        """
    )
    op.execute(
        """
        DELETE FROM scene_map_annotation_item
        WHERE project_id NOT IN (SELECT id FROM scene_map_project)
        """
    )
    op.execute(
        """
        DELETE FROM scene_map_annotation_result_option
        WHERE project_id NOT IN (SELECT id FROM scene_map_project)
        """
    )
    op.execute(
        """
        DELETE FROM scene_map_project_display_field
        WHERE data_source_id NOT IN (SELECT id FROM scene_map_data_source)
        """
    )
    op.execute(
        """
        DELETE FROM scene_map_annotation_item
        WHERE data_source_id NOT IN (SELECT id FROM scene_map_data_source)
        """
    )
    op.execute(
        """
        DELETE FROM scene_map_data_source
        WHERE project_id NOT IN (SELECT id FROM scene_map_project)
        """
    )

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

    op.execute(
        """
        INSERT IGNORE INTO scene_map_data_source_field_snapshot (
            project_id,
            data_source_id,
            source_field_name,
            field_type,
            default_label,
            source_comment,
            sort_order,
            is_deleted,
            created_at,
            updated_at
        )
        SELECT
            project_id,
            data_source_id,
            source_field_name,
            field_type,
            display_alias,
            display_alias,
            sort_order,
            0,
            NOW(),
            NOW()
        FROM scene_map_project_display_field
        WHERE is_deleted = 0
        """
    )
    op.execute(
        """
        INSERT INTO scene_map_data_source_field_snapshot (
            project_id,
            data_source_id,
            source_field_name,
            field_type,
            default_label,
            source_comment,
            sort_order,
            is_deleted,
            created_at,
            updated_at
        )
        SELECT
            item.project_id,
            item.data_source_id,
            item.source_field_name,
            item.field_type,
            item.item_alias,
            item.item_alias,
            item.sort_order + 10000,
            0,
            NOW(),
            NOW()
        FROM scene_map_annotation_item AS item
        LEFT JOIN scene_map_data_source_field_snapshot AS snapshot
          ON snapshot.data_source_id = item.data_source_id
         AND snapshot.source_field_name = item.source_field_name
        WHERE item.is_deleted = 0
          AND snapshot.id IS NULL
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_scene_map_result_option_project",
        "scene_map_annotation_result_option",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_annotation_item_data_source",
        "scene_map_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_annotation_item_project",
        "scene_map_annotation_item",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_display_field_data_source",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_display_field_project",
        "scene_map_project_display_field",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_scene_map_data_source_project",
        "scene_map_data_source",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_scene_map_annotation_item_data_source",
        table_name="scene_map_annotation_item",
    )
    op.drop_index(
        "ix_scene_map_display_field_data_source",
        table_name="scene_map_project_display_field",
    )
    op.drop_index(
        "ix_scene_map_source_field_snapshot_project_sort",
        table_name="scene_map_data_source_field_snapshot",
    )
    op.drop_table("scene_map_data_source_field_snapshot")
