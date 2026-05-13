"""normalize project deleted status and add system dictionaries

Revision ID: 20260513_005
Revises: 20260513_004
Create Date: 2026-05-13 18:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260513_005"
down_revision: str | None = "20260513_004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sys_dict_type",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("dict_code", sa.String(length=64), nullable=False, comment="字典编码"),
        sa.Column("dict_name", sa.String(length=120), nullable=False, comment="字典名称"),
        sa.Column("description", sa.Text(), nullable=False, comment="字典说明"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dict_code", name="uq_sys_dict_type_code"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="系统字典类型表",
    )
    op.create_table(
        "sys_dict_item",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("dict_type_id", sa.Integer(), nullable=False, comment="关联字典类型ID"),
        sa.Column("item_value", sa.String(length=64), nullable=False, comment="字典项值"),
        sa.Column("item_label", sa.String(length=120), nullable=False, comment="字典项展示名称"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("description", sa.String(length=500), nullable=False, comment="字典项说明"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, comment="是否启用"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.ForeignKeyConstraint(
            ["dict_type_id"],
            ["sys_dict_type.id"],
            name="fk_sys_dict_item_type",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dict_type_id", "item_value", name="uq_sys_dict_item_type_value"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="系统字典项表",
    )
    op.create_index("ix_sys_dict_item_type_sort", "sys_dict_item", ["dict_type_id", "sort_order"])
    op.execute(
        """
        INSERT IGNORE INTO sys_dict_type (
            dict_code,
            dict_name,
            description,
            is_enabled,
            created_at,
            updated_at
        )
        VALUES (
            'project_status',
            '项目状态',
            '系统流程类枚举：项目信息业务状态，不包含删除状态；删除由 is_deleted 表达。',
            1,
            NOW(),
            NOW()
        )
        """
    )
    op.execute(
        """
        INSERT IGNORE INTO sys_dict_item (
            dict_type_id,
            item_value,
            item_label,
            sort_order,
            description,
            is_enabled,
            is_deleted,
            created_at,
            updated_at
        )
        SELECT
            id,
            'enabled',
            '启用',
            1,
            '项目启用，可继续被规则、批次等下游对象引用。',
            1,
            0,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'project_status'
        """
    )
    op.execute(
        """
        INSERT IGNORE INTO sys_dict_item (
            dict_type_id,
            item_value,
            item_label,
            sort_order,
            description,
            is_enabled,
            is_deleted,
            created_at,
            updated_at
        )
        SELECT
            id,
            'disabled',
            '停用',
            2,
            '项目停用，不允许继续创建新规则和新批次引用。',
            1,
            0,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'project_status'
        """
    )
    op.execute(
        """
        UPDATE scene_map_project
        SET status = 'disabled',
            is_deleted = 1
        WHERE status = 'deleted'
        """
    )
    op.alter_column(
        "scene_map_project",
        "status",
        existing_type=sa.String(length=32),
        existing_nullable=False,
        comment="项目业务状态：enabled=启用，disabled=停用；删除由 is_deleted 表示",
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
            '20260513_005',
            '20260513_004',
            '规范项目删除状态并新增系统字典',
            '创建 sys_dict_type 和 sys_dict_item 系统字典表，初始化项目状态 enabled/disabled；移除项目 status=deleted 的业务含义，将历史 deleted 状态统一修正为 status=disabled 且 is_deleted=1。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260513_005'")
    op.drop_index("ix_sys_dict_item_type_sort", table_name="sys_dict_item")
    op.drop_table("sys_dict_item")
    op.drop_table("sys_dict_type")
    op.alter_column(
        "scene_map_project",
        "status",
        existing_type=sa.String(length=32),
        existing_nullable=False,
        comment="项目状态",
    )
    op.execute(
        """
        UPDATE scene_map_project
        SET status = 'deleted'
        WHERE is_deleted = 1
          AND status = 'disabled'
        """
    )
