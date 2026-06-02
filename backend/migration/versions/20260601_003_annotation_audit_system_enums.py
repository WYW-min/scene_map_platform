"""add annotation quality and audit system enums

Revision ID: 20260601_003
Revises: 20260601_002
Create Date: 2026-06-01 18:40:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "20260601_003"
down_revision: str | None = "20260601_002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


DICT_TYPES = [
    (
        "annotation_condition_type",
        "标注条件类型",
        (
            "系统流程类枚举：标注批次条件用途，"
            "区分样本筛选条件与任务分配条件。"
        ),
        [
            ("sample", "样本筛选条件", 1, "创建标注批次时用于圈选样本。"),
            ("assignment", "任务分配条件", 2, "发布标注批次时用于分配任务。"),
        ],
    ),
    (
        "annotation_task_assignment_operation_type",
        "标注任务分配操作类型",
        "系统流程类枚举：标注任务处理人分配和转交记录类型。",
        [
            ("publish_assign", "发布分配", 1, "发布批次时按分配项显式分配。"),
            (
                "publish_assign_default",
                "发布默认分配",
                2,
                "发布批次时将剩余任务默认分配给创建者。",
            ),
            ("transfer", "转交", 3, "单条标注任务转交。"),
            ("batch_transfer", "批量转交", 4, "批量标注任务转交。"),
        ],
    ),
    (
        "annotation_quality_result",
        "标注批次质检结果",
        "系统流程类枚举：批次级质检结果快照。",
        [
            ("passed", "质检通过", 1, "批次质检通过。"),
            ("rejected", "质检打回", 2, "批次质检打回，需要重新标注。"),
        ],
    ),
    (
        "annotation_quality_decision",
        "标注单条质检判定",
        "系统流程类枚举：质检包内单条任务的质检判定。",
        [
            ("pending", "待定", 1, "尚未做出单条质检判定。"),
            ("pass", "通过", 2, "单条质检判定为通过。"),
            ("fail", "不通过", 3, "单条质检判定为不通过。"),
        ],
    ),
    (
        "audit_operation_result",
        "审计操作结果",
        "系统审计类枚举：业务操作审计日志记录结果。",
        [
            ("success", "成功", 1, "业务操作执行成功。"),
            ("failure", "失败", 2, "业务操作执行失败。"),
        ],
    ),
    (
        "audit_operation_type",
        "审计操作类型",
        "系统审计类枚举：业务操作审计日志的粗粒度动作分类。",
        [
            ("create", "新建", 1, "新建业务对象。"),
            ("update", "编辑", 2, "编辑业务对象。"),
            ("delete", "删除", 3, "删除业务对象。"),
            ("import", "导入", 4, "批量导入业务对象。"),
            ("publish", "发布", 5, "发布业务对象。"),
            ("offline", "下线", 6, "下线业务对象。"),
            ("enable", "启用", 7, "启用业务对象。"),
            ("disable", "停用", 8, "停用业务对象。"),
            ("close", "关闭", 9, "关闭业务对象。"),
            ("transfer", "转交", 10, "转交任务或处理权。"),
            ("annotate", "标注", 11, "保存标注结果。"),
            ("complete", "完成", 12, "完成业务流程节点。"),
            ("quality", "质检", 13, "保存质检通过结果。"),
            ("reject", "打回", 14, "质检或流程打回。"),
        ],
    ),
    (
        "audit_target_type",
        "审计操作对象类型",
        "系统审计类枚举：业务操作审计日志的目标对象分类。",
        [
            ("project", "项目", 1, "项目信息。"),
            ("scene_category_purpose", "场景分类", 2, "场景三级分类。"),
            ("scene_category_import", "场景分类导入", 3, "场景分类批量导入。"),
            ("standard_rule", "标准规则", 4, "标准规则主体。"),
            ("standard_rule_import", "标准规则导入", 5, "标准规则批量导入。"),
            ("annotation_batch", "标注批次", 6, "数据标注批次。"),
            ("annotation_task", "标注任务", 7, "数据标注任务。"),
            ("annotation_quality", "标注质检", 8, "数据标注质检结果。"),
        ],
    ),
    (
        "audit_module_code",
        "审计业务模块编码",
        "系统审计类枚举：业务操作审计日志的模块归属。",
        [
            ("information.project", "信息配置-项目信息", 1, "项目信息模块。"),
            ("information.scene", "信息配置-场景信息", 2, "场景信息模块。"),
            ("standard.rule", "标准规则库", 3, "标准规则库模块。"),
            ("annotation.overview", "数据标注-数据概览", 4, "数据标注数据概览子模块。"),
            ("annotation.management", "数据标注-标注管理", 5, "数据标注标注管理子模块。"),
        ],
    ),
]


def upgrade() -> None:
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
            '20260601_003',
            '20260601_002',
            '补充标注质检与审计系统枚举',
            CONCAT(
                '补充标注条件类型、任务分配操作类型、',
                '质检结果、单条质检判定，',
                '以及审计结果、审计操作类型、审计对象类型、',
                '审计模块编码系统字典，并细化数据标注审计模块。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260601_003'")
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


def _sql(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"
