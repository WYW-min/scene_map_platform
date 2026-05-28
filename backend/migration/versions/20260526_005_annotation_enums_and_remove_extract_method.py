"""annotation enums and remove extract method

Revision ID: 20260526_005
Revises: 20260526_004
Create Date: 2026-05-26 20:05:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260526_005"
down_revision: str | None = "20260526_004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ANNOTATION_BATCH_TABLE = "scm_annotation_batch"

DICT_TYPES = [
    (
        "annotation_batch_status",
        "标注批次状态",
        "系统流程类枚举：数据标注批次状态。",
        [
            ("unpublished", "未发布", 1, "批次已创建但尚未发布。"),
            ("in_progress", "进行中", 2, "批次已发布，标注任务正在处理。"),
            ("annotation_completed", "标注完成", 3, "批次内标注任务已完成。"),
            ("rejected", "已打回", 4, "质检打回后等待重新标注。"),
            ("quality_completed", "质检完成", 5, "批次质检已通过。"),
            ("closed", "已关闭", 6, "批次已关闭，不再流转。"),
        ],
    ),
    (
        "annotation_task_status",
        "标注任务状态",
        "系统流程类枚举：数据标注任务状态。",
        [
            ("unannotated", "未标注", 1, "任务尚未提交标注结果。"),
            ("annotated", "已标注", 2, "任务已提交标注结果。"),
        ],
    ),
    (
        "logic_relation",
        "条件连接关系",
        "系统流程类枚举：标准规则项与样本筛选条件之间的连接关系。",
        [
            ("and", "且", 1, "当前条件与下一条件为且关系。"),
            ("or", "或", 2, "当前条件与下一条件为或关系。"),
        ],
    ),
    (
        "condition_operator",
        "条件操作符",
        "系统流程类枚举：标准规则项与样本筛选条件共用操作符；字段类型适配矩阵由领域契约校验。",
        [
            ("包含", "包含", 1, "字符串包含判断。"),
            ("不包含", "不包含", 2, "字符串不包含判断。"),
            ("为空", "为空", 3, "空值判断。"),
            ("等于", "等于", 4, "等值判断。"),
            ("不等于", "不等于", 5, "不等值判断。"),
            ("大于", "大于", 6, "数值大于判断。"),
            ("大于等于", "大于等于", 7, "数值大于等于判断。"),
            ("小于", "小于", 8, "数值小于判断。"),
            ("小于等于", "小于等于", 9, "数值小于等于判断。"),
            ("介于", "介于", 10, "闭区间判断。"),
            ("不介于", "不介于", 11, "闭区间外判断。"),
        ],
    ),
]


def upgrade() -> None:
    op.drop_column(ANNOTATION_BATCH_TABLE, "extract_method")
    _insert_system_dicts()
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
            '20260526_005',
            '20260526_004',
            '补充标注与条件系统枚举',
            '补充标注批次状态、标注任务状态、条件连接关系、条件操作符系统枚举，并移除标注批次抽取方式字段。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.add_column(
        ANNOTATION_BATCH_TABLE,
        sa.Column(
            "extract_method",
            sa.String(length=32),
            nullable=False,
            server_default="random",
            comment="抽取方式",
        ),
    )
    _delete_system_dicts()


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


def _delete_system_dicts() -> None:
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


def _sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
