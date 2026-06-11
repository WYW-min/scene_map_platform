"""add standard rule tables

Revision ID: 20260519_001
Revises: 20260518_002
Create Date: 2026-05-19 14:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260519_001"
down_revision: str | None = "20260518_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


RULE_TABLE = "scene_map_project_standard_rule"
VERSION_TABLE = "scene_map_project_standard_rule_version"
ITEM_TABLE = "scene_map_project_standard_rule_item"


def upgrade() -> None:
    op.create_table(
        RULE_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column(
            "tertiary_category_id", sa.Integer(), nullable=False, comment="关联场景三级分类ID"
        ),
        sa.Column("rule_name", sa.String(length=120), nullable=False, comment="标准规则名称"),
        sa.Column(
            "active_rule_name",
            sa.String(length=120),
            sa.Computed(
                "case when `is_deleted` = 0 then `rule_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除标准规则名称，用于同项目唯一约束",
        ),
        sa.Column(
            "rule_type",
            sa.String(length=32),
            nullable=False,
            comment="规则类型：deterministic=确定性，non_deterministic=非确定性",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            comment="规则状态：unpublished=未发布，active=生效中，offline=已下线",
        ),
        sa.Column("current_version_id", sa.Integer(), nullable=True, comment="当前规则版本ID"),
        sa.Column("reference_text", sa.Text(), nullable=False, comment="参考数据或规则说明"),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
            comment="软删除标识",
        ),
        sa.Column(
            "published_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="最近发布人外部用户唯一标识",
        ),
        sa.Column(
            "published_by",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="最近发布人",
        ),
        sa.Column("published_at", sa.DateTime(), nullable=True, comment="最近发布时间"),
        sa.Column(
            "offline_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="最近下线人外部用户唯一标识",
        ),
        sa.Column(
            "offline_by",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="最近下线人",
        ),
        sa.Column("offline_at", sa.DateTime(), nullable=True, comment="最近下线时间"),
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人外部用户唯一标识",
        ),
        sa.Column(
            "created_by",
            sa.String(length=80),
            nullable=False,
            server_default="system",
            comment="创建人",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.Column(
            "updated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="更新人外部用户唯一标识",
        ),
        sa.Column(
            "updated_by",
            sa.String(length=80),
            nullable=False,
            server_default="system",
            comment="更新人",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="更新时间",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["scene_map_project.id"],
            name="fk_scene_map_project_standard_rule_project",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tertiary_category_id"],
            ["scene_map_project_scene_category_tertiary.id"],
            name="fk_scene_map_project_standard_rule_category",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id",
            "active_rule_name",
            name="uq_scene_map_project_standard_rule_project_name",
        ),
        comment="项目标准规则主体表",
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_project_status",
        RULE_TABLE,
        ["project_id", "status"],
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_category",
        RULE_TABLE,
        ["tertiary_category_id", "status"],
    )
    op.create_index("ix_scene_map_project_standard_rule_created", RULE_TABLE, ["created_at"])

    op.create_table(
        VERSION_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("rule_id", sa.Integer(), nullable=False, comment="关联标准规则主体ID"),
        sa.Column("version_no", sa.Integer(), nullable=False, comment="版本序号，从1开始"),
        sa.Column(
            "version_label", sa.String(length=32), nullable=False, comment="版本展示号，例如V1.0"
        ),
        sa.Column("rule_items_snapshot", sa.JSON(), nullable=False, comment="规则项不可变快照JSON"),
        sa.Column(
            "edited_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="编辑人外部用户唯一标识",
        ),
        sa.Column(
            "edited_by",
            sa.String(length=80),
            nullable=False,
            server_default="system",
            comment="编辑人",
        ),
        sa.Column(
            "edited_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="编辑时间",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            [f"{RULE_TABLE}.id"],
            name="fk_scene_map_project_standard_rule_version_rule",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "rule_id", "version_no", name="uq_scene_map_project_standard_rule_version_no"
        ),
        comment="项目标准规则版本快照表",
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_version_rule",
        VERSION_TABLE,
        ["rule_id", "version_no"],
    )
    op.create_foreign_key(
        "fk_scene_map_project_standard_rule_current_version",
        RULE_TABLE,
        VERSION_TABLE,
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        ITEM_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("rule_version_id", sa.Integer(), nullable=False, comment="关联规则版本ID"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="规则项排序，从1开始"),
        sa.Column(
            "source_field_name", sa.String(length=120), nullable=False, comment="外部数据源字段名"
        ),
        sa.Column("field_type", sa.String(length=64), nullable=False, comment="字段类型"),
        sa.Column(
            "field_label",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="字段展示名称",
        ),
        sa.Column("operator", sa.String(length=32), nullable=False, comment="规则项操作符"),
        sa.Column("compare_value", sa.Text(), nullable=False, comment="比较值"),
        sa.Column("compare_value_end", sa.Text(), nullable=False, comment="介于类操作符结束值"),
        sa.Column("weight", sa.Integer(), nullable=False, comment="规则项权重，0到100"),
        sa.Column(
            "logic_relation",
            sa.String(length=16),
            nullable=False,
            server_default="",
            comment="与下一条规则项的连接关系：and=且，or=或，空=无",
        ),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(
            ["rule_version_id"],
            [f"{VERSION_TABLE}.id"],
            name="fk_scene_map_project_standard_rule_item_version",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "rule_version_id", "sort_order", name="uq_scene_map_project_standard_rule_item_sort"
        ),
        comment="项目标准规则项表",
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_item_version",
        ITEM_TABLE,
        ["rule_version_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_standard_rule_item_field", ITEM_TABLE, ["source_field_name"]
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
            '20260519_001',
            '20260518_002',
            '新增标准规则库表',
            CONCAT(
                '新增项目标准规则主体、规则版本快照、规则项三张表；',
                '规则主体承载状态和当前版本，规则版本与规则项保留不可变历史快照。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260519_001'")
    op.drop_index("ix_scene_map_project_standard_rule_item_field", table_name=ITEM_TABLE)
    op.drop_index("ix_scene_map_project_standard_rule_item_version", table_name=ITEM_TABLE)
    op.drop_table(ITEM_TABLE)
    op.drop_constraint(
        "fk_scene_map_project_standard_rule_current_version", RULE_TABLE, type_="foreignkey"
    )
    op.drop_index("ix_scene_map_project_standard_rule_version_rule", table_name=VERSION_TABLE)
    op.drop_table(VERSION_TABLE)
    op.drop_index("ix_scene_map_project_standard_rule_created", table_name=RULE_TABLE)
    op.drop_index("ix_scene_map_project_standard_rule_category", table_name=RULE_TABLE)
    op.drop_index("ix_scene_map_project_standard_rule_project_status", table_name=RULE_TABLE)
    op.drop_table(RULE_TABLE)
