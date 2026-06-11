"""create project information tables

Revision ID: 20260513_001
Revises:
Create Date: 2026-05-13 11:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260513_001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scene_map_project",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_code", sa.String(length=64), nullable=False, comment="项目编码"),
        sa.Column("project_name", sa.String(length=80), nullable=False, comment="项目名称"),
        sa.Column("owner_id", sa.String(length=128), nullable=False, comment="项目负责人ID"),
        sa.Column("owner_name", sa.String(length=80), nullable=False, comment="项目负责人姓名"),
        sa.Column("start_date", sa.Date(), nullable=False, comment="项目开始日期"),
        sa.Column("end_date", sa.Date(), nullable=False, comment="项目结束日期"),
        sa.Column("description", sa.Text(), nullable=False, comment="项目描述"),
        sa.Column("status", sa.String(length=32), nullable=False, comment="项目状态"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_by", sa.String(length=80), nullable=False, comment="创建人"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_by", sa.String(length=80), nullable=False, comment="更新人"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_code", name="uq_scene_map_project_project_code"),
        sa.UniqueConstraint("project_name", name="uq_scene_map_project_name"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目信息主表",
    )
    op.create_index(
        "ix_scene_map_project_status_owner",
        "scene_map_project",
        ["status", "owner_name"],
    )

    op.create_table(
        "scene_map_data_source",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("source_type", sa.String(length=32), nullable=False, comment="数据源类型"),
        sa.Column("source_name", sa.String(length=120), nullable=False, comment="数据源名称"),
        sa.Column("source_table", sa.String(length=160), nullable=False, comment="外部数据源表名"),
        sa.Column("description", sa.Text(), nullable=False, comment="数据源表描述"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_scene_map_data_source_project"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目依赖数据源配置表",
    )
    op.create_index(
        "ix_scene_map_data_source_type_name",
        "scene_map_data_source",
        ["source_type", "source_name"],
    )

    op.create_table(
        "scene_map_project_display_field",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("data_source_id", sa.Integer(), nullable=False, comment="关联数据源配置ID"),
        sa.Column(
            "source_field_name", sa.String(length=120), nullable=False, comment="外部数据源字段名"
        ),
        sa.Column("field_type", sa.String(length=64), nullable=False, comment="字段类型"),
        sa.Column(
            "display_alias", sa.String(length=120), nullable=False, comment="任务列表展示别名"
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "source_field_name",
            name="uq_scene_map_display_field_project_field",
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目任务列表展示字段配置表",
    )
    op.create_index(
        "ix_scene_map_display_field_project_sort",
        "scene_map_project_display_field",
        ["project_id", "sort_order"],
    )

    op.create_table(
        "scene_map_annotation_item",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("data_source_id", sa.Integer(), nullable=False, comment="关联数据源配置ID"),
        sa.Column(
            "source_field_name", sa.String(length=120), nullable=False, comment="外部数据源字段名"
        ),
        sa.Column("field_type", sa.String(length=64), nullable=False, comment="字段类型"),
        sa.Column("item_alias", sa.String(length=120), nullable=False, comment="标注弹窗展示名称"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "source_field_name",
            name="uq_scene_map_annotation_item_project_field",
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目标注项字段配置表",
    )
    op.create_index(
        "ix_scene_map_annotation_item_project_sort",
        "scene_map_annotation_item",
        ["project_id", "sort_order"],
    )

    op.create_table(
        "scene_map_annotation_result_option",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("result_name", sa.String(length=80), nullable=False, comment="标注结果名称"),
        sa.Column("result_code", sa.String(length=80), nullable=False, comment="标注结果编码"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "result_code", name="uq_scene_map_result_project_code"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="项目标注结果选项配置表",
    )
    op.create_index(
        "ix_scene_map_result_project_sort",
        "scene_map_annotation_result_option",
        ["project_id", "sort_order"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_scene_map_result_project_sort", table_name="scene_map_annotation_result_option"
    )
    op.drop_table("scene_map_annotation_result_option")
    op.drop_index(
        "ix_scene_map_annotation_item_project_sort", table_name="scene_map_annotation_item"
    )
    op.drop_table("scene_map_annotation_item")
    op.drop_index(
        "ix_scene_map_display_field_project_sort", table_name="scene_map_project_display_field"
    )
    op.drop_table("scene_map_project_display_field")
    op.drop_index("ix_scene_map_data_source_type_name", table_name="scene_map_data_source")
    op.drop_table("scene_map_data_source")
    op.drop_index("ix_scene_map_project_status_owner", table_name="scene_map_project")
    op.drop_table("scene_map_project")
