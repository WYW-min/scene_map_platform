"""add annotation batch and task tables

Revision ID: 20260526_001
Revises: 20260522_002
Create Date: 2026-05-26 17:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260526_001"
down_revision: str | None = "20260522_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BATCH_TABLE = "scene_map_batch"
CONDITION_TABLE = "scene_map_batch_filter_condition"
TASK_TABLE = "scene_map_annotation_task"
ASSIGNMENT_TABLE = "scene_map_annotation_task_assignment"
RECORD_TABLE = "scene_map_annotation_record"


def upgrade() -> None:
    op.create_table(
        BATCH_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("batch_code", sa.String(length=80), nullable=False, comment="批次业务编号"),
        sa.Column("batch_name", sa.String(length=120), nullable=False, comment="批次名称"),
        sa.Column("description", sa.Text(), nullable=False, comment="业务描述"),
        sa.Column(
            "extract_method",
            sa.String(length=32),
            nullable=False,
            server_default="random",
            comment="抽取方式",
        ),
        sa.Column("limit_count", sa.Integer(), nullable=False, comment="抽取条数"),
        sa.Column("status", sa.String(length=32), nullable=False, comment="批次状态"),
        sa.Column(
            "task_total", sa.Integer(), nullable=False, server_default="0", comment="任务总数"
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
            comment="软删除标识",
        ),
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人ID",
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
            comment="更新人ID",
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
        sa.Column(
            "published_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="发布人ID",
        ),
        sa.Column(
            "published_by",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="发布人",
        ),
        sa.Column("published_at", sa.DateTime(), nullable=True, comment="发布时间"),
        sa.Column("completed_at", sa.DateTime(), nullable=True, comment="标注完成时间"),
        sa.Column("quality_completed_at", sa.DateTime(), nullable=True, comment="质检完成时间"),
        sa.Column("closed_at", sa.DateTime(), nullable=True, comment="关闭时间"),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["scene_map_project.id"],
            name="fk_scene_map_batch_project",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_code", name="uq_scene_map_batch_batch_code"),
        comment="数据标注批次表",
    )
    op.create_index("ix_scene_map_batch_project_status", BATCH_TABLE, ["project_id", "status"])
    op.create_index("ix_scene_map_batch_project_created", BATCH_TABLE, ["project_id", "created_at"])

    op.create_table(
        CONDITION_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("batch_id", sa.Integer(), nullable=False, comment="关联批次ID"),
        sa.Column(
            "condition_type",
            sa.String(length=32),
            nullable=False,
            comment="条件类型：sample/assignment",
        ),
        sa.Column(
            "source_field_name", sa.String(length=120), nullable=False, comment="数据源字段名"
        ),
        sa.Column("field_type", sa.String(length=64), nullable=False, comment="字段类型"),
        sa.Column("operator", sa.String(length=32), nullable=False, comment="操作符"),
        sa.Column("filter_value", sa.Text(), nullable=False, comment="筛选值"),
        sa.Column("filter_value_end", sa.Text(), nullable=False, comment="筛选结束值"),
        sa.Column(
            "logic_relation",
            sa.String(length=16),
            nullable=False,
            server_default="and",
            comment="连接关系",
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, comment="排序号"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            [f"{BATCH_TABLE}.id"],
            name="fk_scene_map_batch_filter_condition_batch",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="标注批次样本筛选和任务分配条件表",
    )
    op.create_index(
        "ix_scene_map_batch_filter_condition_batch_type",
        CONDITION_TABLE,
        ["batch_id", "condition_type", "sort_order"],
    )

    op.create_table(
        TASK_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("batch_id", sa.Integer(), nullable=False, comment="关联批次ID"),
        sa.Column(
            "source_type",
            sa.String(length=32),
            nullable=False,
            server_default="static",
            comment="样本来源类型",
        ),
        sa.Column(
            "source_name",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="样本来源名称",
        ),
        sa.Column(
            "source_table",
            sa.String(length=160),
            nullable=False,
            server_default="",
            comment="样本来源表",
        ),
        sa.Column(
            "source_sample_id", sa.String(length=120), nullable=False, comment="原始样本主键"
        ),
        sa.Column("sample_snapshot", sa.JSON(), nullable=False, comment="样本字段快照"),
        sa.Column(
            "prediction_result",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="预测结果",
        ),
        sa.Column(
            "prediction_method",
            sa.String(length=32),
            nullable=False,
            server_default="",
            comment="预测方式",
        ),
        sa.Column(
            "predicted_level_2",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="预测二级分类",
        ),
        sa.Column(
            "predicted_level_3",
            sa.String(length=120),
            nullable=False,
            server_default="",
            comment="预测三级分类",
        ),
        sa.Column(
            "current_handler_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="当前处理人ID",
        ),
        sa.Column(
            "current_handler",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="当前处理人",
        ),
        sa.Column("status", sa.String(length=32), nullable=False, comment="任务状态"),
        sa.Column("current_record_id", sa.Integer(), nullable=True, comment="当前有效标注记录ID"),
        sa.Column(
            "task_version", sa.Integer(), nullable=False, server_default="1", comment="任务版本号"
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
            comment="软删除标识",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="更新时间",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            [f"{BATCH_TABLE}.id"],
            name="fk_scene_map_annotation_task_batch",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "batch_id", "source_sample_id", name="uq_scene_map_annotation_task_batch_sample"
        ),
        comment="数据标注任务表",
    )
    op.create_index("ix_scene_map_annotation_task_batch_status", TASK_TABLE, ["batch_id", "status"])
    op.create_index(
        "ix_scene_map_annotation_task_handler", TASK_TABLE, ["current_handler_id", "status"]
    )

    op.create_table(
        ASSIGNMENT_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("task_id", sa.Integer(), nullable=False, comment="关联任务ID"),
        sa.Column("batch_id", sa.Integer(), nullable=False, comment="关联批次ID"),
        sa.Column(
            "from_handler_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="原处理人ID",
        ),
        sa.Column(
            "from_handler",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="原处理人",
        ),
        sa.Column(
            "to_handler_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="新处理人ID",
        ),
        sa.Column(
            "to_handler",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="新处理人",
        ),
        sa.Column("operation_type", sa.String(length=32), nullable=False, comment="操作类型"),
        sa.Column(
            "operated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="操作人ID",
        ),
        sa.Column(
            "operated_by", sa.String(length=80), nullable=False, server_default="", comment="操作人"
        ),
        sa.Column(
            "operated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="操作时间",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            [f"{TASK_TABLE}.id"],
            name="fk_scene_map_annotation_task_assignment_task",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            [f"{BATCH_TABLE}.id"],
            name="fk_scene_map_annotation_task_assignment_batch",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="数据标注任务分配转交记录表",
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_task",
        ASSIGNMENT_TABLE,
        ["task_id", "operated_at"],
    )
    op.create_index(
        "ix_scene_map_annotation_task_assignment_batch",
        ASSIGNMENT_TABLE,
        ["batch_id", "operated_at"],
    )

    op.create_table(
        RECORD_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("task_id", sa.Integer(), nullable=False, comment="关联任务ID"),
        sa.Column("batch_id", sa.Integer(), nullable=False, comment="关联批次ID"),
        sa.Column("item_id", sa.Integer(), nullable=False, comment="关联标注项ID"),
        sa.Column("result_option_id", sa.Integer(), nullable=False, comment="关联标注结果选项ID"),
        sa.Column("result_code", sa.String(length=80), nullable=False, comment="标注结果编码"),
        sa.Column("result_name", sa.String(length=80), nullable=False, comment="标注结果名称"),
        sa.Column(
            "annotated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="标注人ID",
        ),
        sa.Column(
            "annotated_by",
            sa.String(length=80),
            nullable=False,
            server_default="",
            comment="标注人",
        ),
        sa.Column(
            "annotated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="标注时间",
        ),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.Column(
            "is_current",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
            comment="是否当前有效记录",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            [f"{TASK_TABLE}.id"],
            name="fk_scene_map_annotation_record_task",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            [f"{BATCH_TABLE}.id"],
            name="fk_scene_map_annotation_record_batch",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["scene_map_project_annotation_item.id"],
            name="fk_scene_map_annotation_record_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["result_option_id"],
            ["scene_map_project_annotation_result_option.id"],
            name="fk_scene_map_annotation_record_result",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="数据标注结果记录表",
    )
    op.create_index(
        "ix_scene_map_annotation_record_task_current", RECORD_TABLE, ["task_id", "is_current"]
    )
    op.create_index(
        "ix_scene_map_annotation_record_batch_result", RECORD_TABLE, ["batch_id", "result_code"]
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
            '20260526_001',
            '20260522_002',
            '新增数据标注批次和任务表',
            '新增批次、筛选条件、标注任务、任务分配记录、标注结果记录五张表，支撑数据标注主链路。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_scene_map_annotation_record_batch_result", table_name=RECORD_TABLE)
    op.drop_index("ix_scene_map_annotation_record_task_current", table_name=RECORD_TABLE)
    op.drop_table(RECORD_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_batch", table_name=ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_assignment_task", table_name=ASSIGNMENT_TABLE)
    op.drop_table(ASSIGNMENT_TABLE)
    op.drop_index("ix_scene_map_annotation_task_handler", table_name=TASK_TABLE)
    op.drop_index("ix_scene_map_annotation_task_batch_status", table_name=TASK_TABLE)
    op.drop_table(TASK_TABLE)
    op.drop_index("ix_scene_map_batch_filter_condition_batch_type", table_name=CONDITION_TABLE)
    op.drop_table(CONDITION_TABLE)
    op.drop_index("ix_scene_map_batch_project_created", table_name=BATCH_TABLE)
    op.drop_index("ix_scene_map_batch_project_status", table_name=BATCH_TABLE)
    op.drop_table(BATCH_TABLE)
