"""add generic import job tables

Revision ID: 20260605_001
Revises: 20260604_002
Create Date: 2026-06-05 14:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260605_001"
down_revision: str | None = "20260604_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


DICT_TYPES = [
    (
        "import_job_type",
        "导入任务类型",
        "系统流程类枚举：通用导入任务的业务类型。",
        [
            ("scene_category", "场景分类导入", 1, "信息配置-场景信息批量导入。"),
            ("standard_rule", "标准规则导入", 2, "标准规则库批量导入。"),
        ],
    ),
    (
        "import_job_status",
        "导入任务状态",
        "系统流程类枚举：通用导入任务校验与写入流程状态。",
        [
            ("validating", "校验中", 1, "导入任务正在校验。"),
            ("validated", "校验通过", 2, "导入任务已校验通过，等待写入。"),
            ("validation_rejected", "校验未通过", 3, "导入任务已完成校验，但数据未通过业务校验。"),
            ("validation_error", "校验异常", 4, "导入任务校验过程异常，未完成校验。"),
            ("running", "写入中", 5, "导入任务正在写入。"),
            ("paused", "已中断", 6, "导入任务已中断，可继续写入。"),
            ("resetting", "取消写入中", 7, "用户已请求取消当前写入，系统正在回退到待写入。"),
            ("succeeded", "写入成功", 8, "导入任务已全部写入成功。"),
            ("failed_retryable", "可重试失败", 9, "导入任务写入失败，可继续重试。"),
            ("failed", "失败", 10, "导入任务失败且不可继续。"),
            ("cancelling", "取消中", 11, "用户已请求取消，系统正在中止当前任务。"),
            ("cancelled", "已取消", 12, "导入任务已取消，未写入业务数据。"),
            ("expired", "已过期", 13, "导入任务已过期。"),
        ],
    ),
]


def upgrade() -> None:
    op.create_table(
        "scm_import_job",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("job_code", sa.String(length=64), nullable=False, comment="导入任务业务编号"),
        sa.Column("import_type", sa.String(length=64), nullable=False, comment="导入类型"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="归属项目ID"),
        sa.Column(
            "source_filename",
            sa.String(length=255),
            nullable=False,
            server_default="",
            comment="源文件名称",
        ),
        sa.Column("status", sa.String(length=32), nullable=False, comment="导入任务状态"),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0", comment="总行数"),
        sa.Column(
            "valid_rows", sa.Integer(), nullable=False, server_default="0", comment="校验通过行数"
        ),
        sa.Column(
            "processed_rows", sa.Integer(), nullable=False, server_default="0", comment="已处理行数"
        ),
        sa.Column(
            "succeeded_rows",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="已成功写入行数",
        ),
        sa.Column(
            "error_count", sa.Integer(), nullable=False, server_default="0", comment="错误数量"
        ),
        sa.Column(
            "warning_count", sa.Integer(), nullable=False, server_default="0", comment="警告数量"
        ),
        sa.Column("errors", sa.JSON(), nullable=False, comment="校验或写入错误明细"),
        sa.Column("warnings", sa.JSON(), nullable=False, comment="校验警告明细"),
        sa.Column("result_summary", sa.JSON(), nullable=False, comment="导入结果摘要"),
        sa.Column("message", sa.Text(), nullable=False, comment="任务提示信息"),
        sa.Column(
            "created_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="创建人外部用户唯一标识",
        ),
        sa.Column(
            "created_by", sa.String(length=80), nullable=False, server_default="", comment="创建人"
        ),
        sa.Column(
            "updated_by_id",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="更新人外部用户唯一标识",
        ),
        sa.Column(
            "updated_by", sa.String(length=80), nullable=False, server_default="", comment="更新人"
        ),
        sa.Column("started_at", sa.DateTime(), nullable=True, comment="开始写入时间"),
        sa.Column("completed_at", sa.DateTime(), nullable=True, comment="完成时间"),
        sa.Column("cancel_requested_at", sa.DateTime(), nullable=True, comment="请求取消时间"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="创建时间",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="更新时间",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_code", name="uq_scm_import_job_code"),
        comment="通用导入任务表",
    )
    op.create_index("ix_scm_import_job_type_status", "scm_import_job", ["import_type", "status"])
    op.create_index("ix_scm_import_job_project", "scm_import_job", ["project_id"])
    op.create_index("ix_scm_import_job_created", "scm_import_job", ["created_at"])
    op.create_table(
        "scm_import_job_item",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("job_id", sa.Integer(), nullable=False, comment="关联导入任务ID"),
        sa.Column("item_order", sa.Integer(), nullable=False, comment="任务内排序号，从1开始"),
        sa.Column(
            "source_row_number",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Excel源行号",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="validated",
            comment="明细处理状态",
        ),
        sa.Column("payload", sa.JSON(), nullable=False, comment="规范化后的行数据"),
        sa.Column("error_message", sa.Text(), nullable=False, comment="明细处理错误"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="创建时间",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="更新时间",
        ),
        sa.ForeignKeyConstraint(["job_id"], ["scm_import_job.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "item_order", name="uq_scm_import_job_item_order"),
        comment="通用导入任务明细表",
    )
    op.create_index("ix_scm_import_job_item_job", "scm_import_job_item", ["job_id", "item_order"])
    _insert_system_dicts()
    _replace_audit_target_type()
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
            '20260605_001',
            '20260604_002',
            'add generic import job tables',
            '新增通用导入任务与任务明细表，补充导入任务类型和状态系统字典，并将导入类审计对象收敛为 import_job。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260605_001'")
    _restore_audit_target_type()
    for dict_code, *_rest in DICT_TYPES:
        op.execute(
            f"""
            DELETE i
            FROM sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            WHERE t.dict_code = {_sql(dict_code)}
            """
        )
        op.execute(f"DELETE FROM sys_dict_type WHERE dict_code = {_sql(dict_code)}")
    op.drop_index("ix_scm_import_job_item_job", table_name="scm_import_job_item")
    op.drop_table("scm_import_job_item")
    op.drop_index("ix_scm_import_job_created", table_name="scm_import_job")
    op.drop_index("ix_scm_import_job_project", table_name="scm_import_job")
    op.drop_index("ix_scm_import_job_type_status", table_name="scm_import_job")
    op.drop_table("scm_import_job")


def _insert_system_dicts() -> None:
    for dict_code, dict_name, description, items in DICT_TYPES:
        op.execute(
            f"""
            INSERT IGNORE INTO sys_dict_type (
                dict_code,
                dict_name,
                description,
                is_enabled,
                created_at,
                updated_at
            )
            VALUES (
                {_sql(dict_code)},
                {_sql(dict_name)},
                {_sql(description)},
                1,
                NOW(),
                NOW()
            )
            """
        )
        for item_value, item_label, sort_order, item_description in items:
            op.execute(
                f"""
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
                    {_sql(item_value)},
                    {_sql(item_label)},
                    {sort_order},
                    {_sql(item_description)},
                    1,
                    0,
                    NOW(),
                    NOW()
                FROM sys_dict_type
                WHERE dict_code = {_sql(dict_code)}
                """
            )


def _replace_audit_target_type() -> None:
    op.execute(
        """
        UPDATE audit_operation_log
        SET target_type = 'import_job'
        WHERE target_type IN ('scene_category_import', 'standard_rule_import')
        """
    )
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'audit_target_type'
          AND i.item_value IN ('scene_category_import', 'standard_rule_import')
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
            'import_job',
            '导入任务',
            4,
            '通用导入任务。',
            1,
            0,
            NOW(),
            NOW()
        FROM sys_dict_type
        WHERE dict_code = 'audit_target_type'
        """
    )


def _restore_audit_target_type() -> None:
    op.execute(
        """
        DELETE i
        FROM sys_dict_item i
        JOIN sys_dict_type t ON i.dict_type_id = t.id
        WHERE t.dict_code = 'audit_target_type'
          AND i.item_value = 'import_job'
        """
    )
    for item_value, item_label, sort_order, description in (
        ("scene_category_import", "场景分类导入", 3, "场景分类批量导入。"),
        ("standard_rule_import", "标准规则导入", 5, "标准规则批量导入。"),
    ):
        op.execute(
            f"""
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
                {_sql(item_value)},
                {_sql(item_label)},
                {sort_order},
                {_sql(description)},
                1,
                0,
                NOW(),
                NOW()
            FROM sys_dict_type
            WHERE dict_code = 'audit_target_type'
            """
        )


def _sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
