"""add scene category tables

Revision ID: 20260518_001
Revises: 20260515_006
Create Date: 2026-05-18 11:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260518_001"
down_revision: str | None = "20260515_006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scene_map_scene",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("scene_name", sa.String(length=80), nullable=False, comment="一级分类名称"),
        sa.Column(
            "active_scene_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `scene_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除一级分类名称，用于同项目唯一约束",
        ),
        sa.Column("scene_definition", sa.Text(), nullable=False, comment="一级分类定义"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column(
            "created_by_id", sa.String(length=128), nullable=False, comment="创建人外部用户唯一标识"
        ),
        sa.Column("created_by", sa.String(length=80), nullable=False, comment="创建人"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column(
            "updated_by_id", sa.String(length=128), nullable=False, comment="更新人外部用户唯一标识"
        ),
        sa.Column("updated_by", sa.String(length=80), nullable=False, comment="更新人"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["scene_map_project.id"],
            name="fk_scene_map_scene_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "project_id", "active_scene_name", name="uq_scene_map_scene_project_active_name"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="场景分类树一级分类表",
    )
    op.create_index(
        "ix_scene_map_scene_project_sort", "scene_map_scene", ["project_id", "sort_order"]
    )
    op.create_index(
        "ix_scene_map_scene_project_created", "scene_map_scene", ["project_id", "created_at"]
    )

    op.create_table(
        "scene_map_industry",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("scene_id", sa.Integer(), nullable=False, comment="关联一级分类ID"),
        sa.Column("industry_name", sa.String(length=80), nullable=False, comment="二级分类名称"),
        sa.Column(
            "active_industry_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `industry_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除二级分类名称，用于同一级分类唯一约束",
        ),
        sa.Column("industry_definition", sa.Text(), nullable=False, comment="二级分类定义"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column(
            "created_by_id", sa.String(length=128), nullable=False, comment="创建人外部用户唯一标识"
        ),
        sa.Column("created_by", sa.String(length=80), nullable=False, comment="创建人"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column(
            "updated_by_id", sa.String(length=128), nullable=False, comment="更新人外部用户唯一标识"
        ),
        sa.Column("updated_by", sa.String(length=80), nullable=False, comment="更新人"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scene_map_scene.id"],
            name="fk_scene_map_industry_scene",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "scene_id", "active_industry_name", name="uq_scene_map_industry_scene_active_name"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="场景分类树二级分类表",
    )
    op.create_index(
        "ix_scene_map_industry_scene_sort", "scene_map_industry", ["scene_id", "sort_order"]
    )
    op.create_index(
        "ix_scene_map_industry_scene_created", "scene_map_industry", ["scene_id", "created_at"]
    )

    op.create_table(
        "scene_map_purpose",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("industry_id", sa.Integer(), nullable=False, comment="关联二级分类ID"),
        sa.Column("purpose_name", sa.String(length=80), nullable=False, comment="三级分类名称"),
        sa.Column(
            "active_purpose_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `purpose_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除三级分类名称，用于同二级分类唯一约束",
        ),
        sa.Column("purpose_definition", sa.Text(), nullable=False, comment="三级分类定义"),
        sa.Column("keywords_text", sa.Text(), nullable=False, comment="关键词，按分号分隔"),
        sa.Column("area", sa.String(length=32), nullable=False, comment="作用区域"),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="软删除标识"),
        sa.Column(
            "created_by_id", sa.String(length=128), nullable=False, comment="创建人外部用户唯一标识"
        ),
        sa.Column("created_by", sa.String(length=80), nullable=False, comment="创建人"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column(
            "updated_by_id", sa.String(length=128), nullable=False, comment="更新人外部用户唯一标识"
        ),
        sa.Column("updated_by", sa.String(length=80), nullable=False, comment="更新人"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.ForeignKeyConstraint(
            ["industry_id"],
            ["scene_map_industry.id"],
            name="fk_scene_map_purpose_industry",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "industry_id", "active_purpose_name", name="uq_scene_map_purpose_industry_active_name"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="场景分类树三级分类表",
    )
    op.create_index(
        "ix_scene_map_purpose_industry_sort", "scene_map_purpose", ["industry_id", "sort_order"]
    )
    op.create_index("ix_scene_map_purpose_area", "scene_map_purpose", ["area"])
    op.create_index("ix_scene_map_purpose_created", "scene_map_purpose", ["created_at"])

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
            '20260518_001',
            '20260515_006',
            '新增场景分类树表',
            CONCAT(
                '创建 scene_map_scene、scene_map_industry、scene_map_purpose 三张表；',
                '按一级分类、二级分类、三级分类分层持久化，并通过未删除名称计算列支持软删除后名称复用。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260518_001'")
    op.drop_index("ix_scene_map_purpose_created", table_name="scene_map_purpose")
    op.drop_index("ix_scene_map_purpose_area", table_name="scene_map_purpose")
    op.drop_index("ix_scene_map_purpose_industry_sort", table_name="scene_map_purpose")
    op.drop_table("scene_map_purpose")
    op.drop_index("ix_scene_map_industry_scene_created", table_name="scene_map_industry")
    op.drop_index("ix_scene_map_industry_scene_sort", table_name="scene_map_industry")
    op.drop_table("scene_map_industry")
    op.drop_index("ix_scene_map_scene_project_created", table_name="scene_map_scene")
    op.drop_index("ix_scene_map_scene_project_sort", table_name="scene_map_scene")
    op.drop_table("scene_map_scene")
