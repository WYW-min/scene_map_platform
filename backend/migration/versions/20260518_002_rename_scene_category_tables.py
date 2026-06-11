"""rename scene category tables

Revision ID: 20260518_002
Revises: 20260518_001
Create Date: 2026-05-18 17:35:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260518_002"
down_revision: str | None = "20260518_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PRIMARY_OLD = "scene_map_scene"
SECONDARY_OLD = "scene_map_industry"
TERTIARY_OLD = "scene_map_purpose"

PRIMARY_NEW = "scene_map_project_scene_category_primary"
SECONDARY_NEW = "scene_map_project_scene_category_secondary"
TERTIARY_NEW = "scene_map_project_scene_category_tertiary"


def upgrade() -> None:
    op.drop_constraint("fk_scene_map_purpose_industry", TERTIARY_OLD, type_="foreignkey")
    op.drop_constraint("fk_scene_map_industry_scene", SECONDARY_OLD, type_="foreignkey")
    op.drop_constraint("fk_scene_map_scene_project", PRIMARY_OLD, type_="foreignkey")

    op.drop_index("ix_scene_map_purpose_created", table_name=TERTIARY_OLD)
    op.drop_index("ix_scene_map_purpose_area", table_name=TERTIARY_OLD)
    op.drop_index("ix_scene_map_purpose_industry_sort", table_name=TERTIARY_OLD)
    op.drop_constraint("uq_scene_map_purpose_industry_active_name", TERTIARY_OLD, type_="unique")

    op.drop_index("ix_scene_map_industry_scene_created", table_name=SECONDARY_OLD)
    op.drop_index("ix_scene_map_industry_scene_sort", table_name=SECONDARY_OLD)
    op.drop_constraint("uq_scene_map_industry_scene_active_name", SECONDARY_OLD, type_="unique")

    op.drop_index("ix_scene_map_scene_project_created", table_name=PRIMARY_OLD)
    op.drop_index("ix_scene_map_scene_project_sort", table_name=PRIMARY_OLD)
    op.drop_constraint("uq_scene_map_scene_project_active_name", PRIMARY_OLD, type_="unique")

    op.rename_table(PRIMARY_OLD, PRIMARY_NEW)
    op.rename_table(SECONDARY_OLD, SECONDARY_NEW)
    op.rename_table(TERTIARY_OLD, TERTIARY_NEW)

    op.drop_column(PRIMARY_NEW, "active_scene_name")
    op.alter_column(
        PRIMARY_NEW,
        "scene_name",
        new_column_name="category_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="一级分类名称",
        existing_comment="一级分类名称",
    )
    op.alter_column(
        PRIMARY_NEW,
        "scene_definition",
        new_column_name="category_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="一级分类定义",
        existing_comment="一级分类定义",
    )
    op.add_column(
        PRIMARY_NEW,
        sa.Column(
            "active_category_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `category_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除一级分类名称，用于同项目唯一约束",
        ),
    )

    op.drop_column(SECONDARY_NEW, "active_industry_name")
    op.alter_column(
        SECONDARY_NEW,
        "scene_id",
        new_column_name="primary_category_id",
        existing_type=sa.Integer(),
        existing_nullable=False,
        comment="关联一级分类ID",
        existing_comment="关联一级分类ID",
    )
    op.alter_column(
        SECONDARY_NEW,
        "industry_name",
        new_column_name="category_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="二级分类名称",
        existing_comment="二级分类名称",
    )
    op.alter_column(
        SECONDARY_NEW,
        "industry_definition",
        new_column_name="category_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="二级分类定义",
        existing_comment="二级分类定义",
    )
    op.add_column(
        SECONDARY_NEW,
        sa.Column(
            "active_category_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `category_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除二级分类名称，用于同一级分类唯一约束",
        ),
    )

    op.drop_column(TERTIARY_NEW, "active_purpose_name")
    op.alter_column(
        TERTIARY_NEW,
        "industry_id",
        new_column_name="secondary_category_id",
        existing_type=sa.Integer(),
        existing_nullable=False,
        comment="关联二级分类ID",
        existing_comment="关联二级分类ID",
    )
    op.alter_column(
        TERTIARY_NEW,
        "purpose_name",
        new_column_name="category_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="三级分类名称",
        existing_comment="三级分类名称",
    )
    op.alter_column(
        TERTIARY_NEW,
        "purpose_definition",
        new_column_name="category_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="三级分类定义",
        existing_comment="三级分类定义",
    )
    op.add_column(
        TERTIARY_NEW,
        sa.Column(
            "active_category_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `category_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除三级分类名称，用于同二级分类唯一约束",
        ),
    )

    op.create_foreign_key(
        "fk_scene_map_project_scene_category_primary_project",
        PRIMARY_NEW,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_primary_project_name",
        PRIMARY_NEW,
        ["project_id", "active_category_name"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_primary_project_sort",
        PRIMARY_NEW,
        ["project_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_primary_project_created",
        PRIMARY_NEW,
        ["project_id", "created_at"],
    )

    op.create_foreign_key(
        "fk_scene_map_project_scene_category_secondary_primary",
        SECONDARY_NEW,
        PRIMARY_NEW,
        ["primary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_secondary_parent_name",
        SECONDARY_NEW,
        ["primary_category_id", "active_category_name"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_secondary_parent_sort",
        SECONDARY_NEW,
        ["primary_category_id", "sort_order"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_secondary_parent_created",
        SECONDARY_NEW,
        ["primary_category_id", "created_at"],
    )

    op.create_foreign_key(
        "fk_scene_map_project_scene_category_tertiary_secondary",
        TERTIARY_NEW,
        SECONDARY_NEW,
        ["secondary_category_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_tertiary_parent_name",
        TERTIARY_NEW,
        ["secondary_category_id", "active_category_name"],
    )
    op.create_index(
        "ix_scene_map_project_scene_category_tertiary_parent_sort",
        TERTIARY_NEW,
        ["secondary_category_id", "sort_order"],
    )
    op.create_index("ix_scene_map_project_scene_category_tertiary_area", TERTIARY_NEW, ["area"])
    op.create_index(
        "ix_scene_map_project_scene_category_tertiary_created", TERTIARY_NEW, ["created_at"]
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
            '20260518_002',
            '20260518_001',
            '规范场景分类表命名',
            CONCAT(
                '将 scene_map_scene、scene_map_industry、scene_map_purpose 重命名为项目场景分类一级、二级、三级表；',
                '同步字段、索引、唯一约束与外键命名，使其符合 <基础目的>_<父对象>_<子对象> 的数据库命名规范。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260518_002'")

    op.drop_constraint(
        "fk_scene_map_project_scene_category_tertiary_secondary", TERTIARY_NEW, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_project_scene_category_secondary_primary", SECONDARY_NEW, type_="foreignkey"
    )
    op.drop_constraint(
        "fk_scene_map_project_scene_category_primary_project", PRIMARY_NEW, type_="foreignkey"
    )

    op.drop_index("ix_scene_map_project_scene_category_tertiary_created", table_name=TERTIARY_NEW)
    op.drop_index("ix_scene_map_project_scene_category_tertiary_area", table_name=TERTIARY_NEW)
    op.drop_index(
        "ix_scene_map_project_scene_category_tertiary_parent_sort", table_name=TERTIARY_NEW
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_tertiary_parent_name", TERTIARY_NEW, type_="unique"
    )

    op.drop_index(
        "ix_scene_map_project_scene_category_secondary_parent_created", table_name=SECONDARY_NEW
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_secondary_parent_sort", table_name=SECONDARY_NEW
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_secondary_parent_name", SECONDARY_NEW, type_="unique"
    )

    op.drop_index(
        "ix_scene_map_project_scene_category_primary_project_created", table_name=PRIMARY_NEW
    )
    op.drop_index(
        "ix_scene_map_project_scene_category_primary_project_sort", table_name=PRIMARY_NEW
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_primary_project_name", PRIMARY_NEW, type_="unique"
    )

    op.drop_column(TERTIARY_NEW, "active_category_name")
    op.alter_column(
        TERTIARY_NEW,
        "secondary_category_id",
        new_column_name="industry_id",
        existing_type=sa.Integer(),
        existing_nullable=False,
        comment="关联二级分类ID",
        existing_comment="关联二级分类ID",
    )
    op.alter_column(
        TERTIARY_NEW,
        "category_name",
        new_column_name="purpose_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="三级分类名称",
        existing_comment="三级分类名称",
    )
    op.alter_column(
        TERTIARY_NEW,
        "category_definition",
        new_column_name="purpose_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="三级分类定义",
        existing_comment="三级分类定义",
    )
    op.add_column(
        TERTIARY_NEW,
        sa.Column(
            "active_purpose_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `purpose_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除三级分类名称，用于同二级分类唯一约束",
        ),
    )

    op.drop_column(SECONDARY_NEW, "active_category_name")
    op.alter_column(
        SECONDARY_NEW,
        "primary_category_id",
        new_column_name="scene_id",
        existing_type=sa.Integer(),
        existing_nullable=False,
        comment="关联一级分类ID",
        existing_comment="关联一级分类ID",
    )
    op.alter_column(
        SECONDARY_NEW,
        "category_name",
        new_column_name="industry_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="二级分类名称",
        existing_comment="二级分类名称",
    )
    op.alter_column(
        SECONDARY_NEW,
        "category_definition",
        new_column_name="industry_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="二级分类定义",
        existing_comment="二级分类定义",
    )
    op.add_column(
        SECONDARY_NEW,
        sa.Column(
            "active_industry_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `industry_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除二级分类名称，用于同一级分类唯一约束",
        ),
    )

    op.drop_column(PRIMARY_NEW, "active_category_name")
    op.alter_column(
        PRIMARY_NEW,
        "category_name",
        new_column_name="scene_name",
        existing_type=sa.String(length=80),
        existing_nullable=False,
        comment="一级分类名称",
        existing_comment="一级分类名称",
    )
    op.alter_column(
        PRIMARY_NEW,
        "category_definition",
        new_column_name="scene_definition",
        existing_type=sa.Text(),
        existing_nullable=False,
        comment="一级分类定义",
        existing_comment="一级分类定义",
    )
    op.add_column(
        PRIMARY_NEW,
        sa.Column(
            "active_scene_name",
            sa.String(length=80),
            sa.Computed(
                "case when `is_deleted` = 0 then `scene_name` else null end", persisted=True
            ),
            nullable=True,
            comment="未删除一级分类名称，用于同项目唯一约束",
        ),
    )

    op.rename_table(TERTIARY_NEW, TERTIARY_OLD)
    op.rename_table(SECONDARY_NEW, SECONDARY_OLD)
    op.rename_table(PRIMARY_NEW, PRIMARY_OLD)

    op.create_foreign_key(
        "fk_scene_map_scene_project",
        PRIMARY_OLD,
        "scene_map_project",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_scene_project_active_name",
        PRIMARY_OLD,
        ["project_id", "active_scene_name"],
    )
    op.create_index("ix_scene_map_scene_project_sort", PRIMARY_OLD, ["project_id", "sort_order"])
    op.create_index("ix_scene_map_scene_project_created", PRIMARY_OLD, ["project_id", "created_at"])

    op.create_foreign_key(
        "fk_scene_map_industry_scene",
        SECONDARY_OLD,
        PRIMARY_OLD,
        ["scene_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_industry_scene_active_name",
        SECONDARY_OLD,
        ["scene_id", "active_industry_name"],
    )
    op.create_index("ix_scene_map_industry_scene_sort", SECONDARY_OLD, ["scene_id", "sort_order"])
    op.create_index(
        "ix_scene_map_industry_scene_created", SECONDARY_OLD, ["scene_id", "created_at"]
    )

    op.create_foreign_key(
        "fk_scene_map_purpose_industry",
        TERTIARY_OLD,
        SECONDARY_OLD,
        ["industry_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_unique_constraint(
        "uq_scene_map_purpose_industry_active_name",
        TERTIARY_OLD,
        ["industry_id", "active_purpose_name"],
    )
    op.create_index(
        "ix_scene_map_purpose_industry_sort", TERTIARY_OLD, ["industry_id", "sort_order"]
    )
    op.create_index("ix_scene_map_purpose_area", TERTIARY_OLD, ["area"])
    op.create_index("ix_scene_map_purpose_created", TERTIARY_OLD, ["created_at"])
