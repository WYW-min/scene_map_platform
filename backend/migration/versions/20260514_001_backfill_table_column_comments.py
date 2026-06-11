"""backfill table and column comments

Revision ID: 20260514_001
Revises: 20260513_005
Create Date: 2026-05-14 11:55:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260514_001"
down_revision: str | None = "20260513_005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE_COMMENTS = {
    "scene_map_project": "项目信息主表",
    "scene_map_project_data_source": "项目依赖数据源配置表",
    "scene_map_project_display_field": "项目任务列表展示字段配置表",
    "scene_map_project_annotation_item": "项目标注项字段配置表",
    "scene_map_project_annotation_result_option": "项目标注结果选项配置表",
    "scene_map_project_data_source_field_snapshot": "项目依赖数据源字段元信息快照表",
    "sys_dict_type": "系统字典类型表",
    "sys_dict_item": "系统字典项表",
}

COLUMN_COMMENTS: dict[str, list[tuple[str, sa.TypeEngine, str]]] = {
    "scene_map_project": [
        ("id", sa.Integer(), "主键ID"),
        ("project_code", sa.String(length=64), "项目编码"),
        ("project_name", sa.String(length=80), "项目名称"),
        ("owner_id", sa.String(length=128), "项目负责人ID"),
        ("owner_name", sa.String(length=80), "项目负责人姓名"),
        ("start_date", sa.Date(), "项目开始日期"),
        ("end_date", sa.Date(), "项目结束日期"),
        ("description", sa.Text(), "项目描述"),
        (
            "status",
            sa.String(length=32),
            "项目业务状态：enabled=启用，disabled=停用；删除由 is_deleted 表示",
        ),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_by", sa.String(length=80), "创建人"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_by", sa.String(length=80), "更新人"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "scene_map_project_data_source": [
        ("id", sa.Integer(), "主键ID"),
        ("project_id", sa.Integer(), "关联项目ID"),
        ("source_type", sa.String(length=32), "数据源类型"),
        ("source_name", sa.String(length=120), "数据源名称"),
        ("source_table", sa.String(length=160), "外部数据源表名"),
        ("description", sa.Text(), "数据源表描述"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "scene_map_project_display_field": [
        ("id", sa.Integer(), "主键ID"),
        ("project_id", sa.Integer(), "关联项目ID"),
        ("data_source_id", sa.Integer(), "关联数据源配置ID"),
        ("source_field_name", sa.String(length=120), "外部数据源字段名"),
        ("field_type", sa.String(length=64), "字段类型"),
        ("display_alias", sa.String(length=120), "任务列表展示别名"),
        ("sort_order", sa.Integer(), "排序号"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "scene_map_project_annotation_item": [
        ("id", sa.Integer(), "主键ID"),
        ("project_id", sa.Integer(), "关联项目ID"),
        ("data_source_id", sa.Integer(), "关联数据源配置ID"),
        ("source_field_name", sa.String(length=120), "外部数据源字段名"),
        ("field_type", sa.String(length=64), "字段类型"),
        ("item_alias", sa.String(length=120), "标注弹窗展示名称"),
        ("sort_order", sa.Integer(), "排序号"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "scene_map_project_annotation_result_option": [
        ("id", sa.Integer(), "主键ID"),
        ("project_id", sa.Integer(), "关联项目ID"),
        ("result_name", sa.String(length=80), "标注结果名称"),
        ("result_code", sa.String(length=80), "标注结果编码"),
        ("sort_order", sa.Integer(), "排序号"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "scene_map_project_data_source_field_snapshot": [
        ("id", sa.Integer(), "主键ID"),
        ("project_id", sa.Integer(), "关联项目ID"),
        ("data_source_id", sa.Integer(), "关联数据源配置ID"),
        ("source_field_name", sa.String(length=120), "外部数据源字段名"),
        ("field_type", sa.String(length=64), "字段类型"),
        ("default_label", sa.String(length=120), "字段默认展示别名"),
        ("source_comment", sa.String(length=500), "外部字段原始描述"),
        ("sort_order", sa.Integer(), "外部字段顺序"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "sys_dict_type": [
        ("id", sa.Integer(), "主键ID"),
        ("dict_code", sa.String(length=64), "字典编码"),
        ("dict_name", sa.String(length=120), "字典名称"),
        ("description", sa.Text(), "字典说明"),
        ("is_enabled", sa.Boolean(), "是否启用"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
    "sys_dict_item": [
        ("id", sa.Integer(), "主键ID"),
        ("dict_type_id", sa.Integer(), "关联字典类型ID"),
        ("item_value", sa.String(length=64), "字典项值"),
        ("item_label", sa.String(length=120), "字典项展示名称"),
        ("sort_order", sa.Integer(), "排序号"),
        ("description", sa.String(length=500), "字典项说明"),
        ("is_enabled", sa.Boolean(), "是否启用"),
        ("is_deleted", sa.Boolean(), "软删除标识"),
        ("created_at", sa.DateTime(), "创建时间"),
        ("updated_at", sa.DateTime(), "更新时间"),
    ],
}


def _set_table_comment(table_name: str, comment: str) -> None:
    op.execute(f"ALTER TABLE `{table_name}` COMMENT = '{comment}'")


def _set_column_comment(
    table_name: str,
    column_name: str,
    existing_type: sa.TypeEngine,
    comment: str,
) -> None:
    if column_name == "id":
        op.execute(
            f"ALTER TABLE `{table_name}` "
            f"MODIFY COLUMN `id` INT NOT NULL AUTO_INCREMENT COMMENT '{comment}'"
        )
        return
    op.alter_column(
        table_name,
        column_name,
        existing_type=existing_type,
        existing_nullable=False,
        comment=comment,
    )


def upgrade() -> None:
    for table_name, comment in TABLE_COMMENTS.items():
        _set_table_comment(table_name, comment)
    for table_name, columns in COLUMN_COMMENTS.items():
        for column_name, existing_type, comment in columns:
            _set_column_comment(table_name, column_name, existing_type, comment)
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
            '20260514_001',
            '20260513_005',
            '回填表与字段注释',
            '对项目信息、项目配置子表、数据源字段快照和系统字典表统一回填表注释与关键字段注释，修复历史迁移已执行后补写注释未生效的问题。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260514_001'")
