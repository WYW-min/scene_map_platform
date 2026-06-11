"""add system enums and business code sequences

Revision ID: 20260522_001
Revises: 20260519_001
Create Date: 2026-05-22 14:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260522_001"
down_revision: str | None = "20260519_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


SEQUENCE_TABLE = "scene_map_sys_business_code_sequence"
PROJECT_TABLE = "scene_map_project"
PRIMARY_TABLE = "scene_map_project_scene_category_primary"
SECONDARY_TABLE = "scene_map_project_scene_category_secondary"
TERTIARY_TABLE = "scene_map_project_scene_category_tertiary"
RULE_TABLE = "scene_map_project_standard_rule"


DICT_TYPES = [
    (
        "standard_rule_status",
        "标准规则状态",
        "系统流程类枚举：标准规则主体状态；删除由 is_deleted 表达。",
        [
            ("unpublished", "未发布", 1, "规则已创建但尚未发布。"),
            ("active", "生效中", 2, "规则已发布并处于生效状态。"),
            ("offline", "已下线", 3, "规则已下线但仍保留历史记录。"),
        ],
    ),
    (
        "standard_rule_type",
        "标准规则类型",
        "系统流程类枚举：标准规则业务类型。",
        [
            ("deterministic", "确定性", 1, "规则结果由确定性条件判断。"),
            ("non_deterministic", "非确定性", 2, "规则结果包含非确定性判断或人工补充。"),
        ],
    ),
    (
        "scene_category_area",
        "场景分类作用区域",
        "系统流程类枚举：场景三级分类作用区域。",
        [
            ("中国大陆", "中国大陆", 1, "作用区域为中国大陆。"),
            ("中国非大陆", "中国非大陆", 2, "作用区域为中国非大陆地区。"),
            ("海外", "海外", 3, "作用区域为海外地区。"),
        ],
    ),
    (
        "runtime_instance_status",
        "服务运行实例状态",
        "系统流程类枚举：服务运行实例基础状态；stale 由视图按心跳过期推断，不落基础状态字段。",
        [
            ("running", "运行中", 1, "服务实例正在运行并持续写入心跳。"),
            ("stopped", "已停止", 2, "服务实例正常关闭。"),
        ],
    ),
    (
        "runtime_health_status",
        "服务运行健康状态",
        "系统流程类枚举：服务运行实例最近健康状态。",
        [
            ("unknown", "未知", 1, "尚未获得有效健康状态。"),
            ("healthy", "健康", 2, "最近健康检查通过。"),
            ("unhealthy", "异常", 3, "最近健康检查失败。"),
            ("stopped", "已停止", 4, "服务实例已停止。"),
        ],
    ),
]


def upgrade() -> None:
    op.create_table(
        SEQUENCE_TABLE,
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("scope_type", sa.String(length=64), nullable=False, comment="编号作用域类型"),
        sa.Column(
            "scope_date", sa.String(length=8), nullable=False, comment="编号日期，格式YYYYMMDD"
        ),
        sa.Column(
            "parent_code",
            sa.String(length=128),
            nullable=False,
            server_default="",
            comment="父级业务编号；顶层对象为空",
        ),
        sa.Column("current_value", sa.Integer(), nullable=False, comment="当前已发流水号"),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "scope_type",
            "scope_date",
            "parent_code",
            name="uq_scene_map_sys_business_code_sequence_scope",
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="系统业务编号流水表",
    )
    op.create_index(
        "ix_scene_map_sys_business_code_sequence_scope",
        SEQUENCE_TABLE,
        ["scope_type", "scope_date"],
    )

    op.drop_constraint("uq_scene_map_project_project_code", PROJECT_TABLE, type_="unique")
    op.alter_column(
        PROJECT_TABLE,
        "project_code",
        existing_type=sa.String(length=64),
        existing_nullable=False,
        comment="项目业务编号",
    )
    op.add_column(
        PRIMARY_TABLE,
        sa.Column("category_code", sa.String(length=64), nullable=True, comment="一级分类业务编号"),
    )
    op.add_column(
        SECONDARY_TABLE,
        sa.Column("category_code", sa.String(length=64), nullable=True, comment="二级分类业务编号"),
    )
    op.add_column(
        TERTIARY_TABLE,
        sa.Column("category_code", sa.String(length=64), nullable=True, comment="三级分类业务编号"),
    )
    op.add_column(
        RULE_TABLE,
        sa.Column("rule_code", sa.String(length=64), nullable=True, comment="标准规则业务编号"),
    )

    _backfill_project_codes()
    _backfill_scene_category_codes()
    _backfill_standard_rule_codes()
    _initialize_sequences()
    _drop_temp_tables()

    op.create_unique_constraint(
        "uq_scene_map_project_project_code", PROJECT_TABLE, ["project_code"]
    )
    op.alter_column(
        PRIMARY_TABLE,
        "category_code",
        existing_type=sa.String(length=64),
        nullable=False,
        comment="一级分类业务编号",
    )
    op.alter_column(
        SECONDARY_TABLE,
        "category_code",
        existing_type=sa.String(length=64),
        nullable=False,
        comment="二级分类业务编号",
    )
    op.alter_column(
        TERTIARY_TABLE,
        "category_code",
        existing_type=sa.String(length=64),
        nullable=False,
        comment="三级分类业务编号",
    )
    op.alter_column(
        RULE_TABLE,
        "rule_code",
        existing_type=sa.String(length=64),
        nullable=False,
        comment="标准规则业务编号",
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_primary_category_code",
        PRIMARY_TABLE,
        ["category_code"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_secondary_category_code",
        SECONDARY_TABLE,
        ["category_code"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_scene_category_tertiary_category_code",
        TERTIARY_TABLE,
        ["category_code"],
    )
    op.create_unique_constraint(
        "uq_scene_map_project_standard_rule_rule_code", RULE_TABLE, ["rule_code"]
    )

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
            '20260522_001',
            '20260519_001',
            '归口系统枚举并新增统一业务编号',
            CONCAT(
                '新增系统业务编号流水表 scene_map_sys_business_code_sequence；',
                '将项目、场景分类、标准规则切换为统一业务编号格式并按历史 created_at 回填；',
                '初始化标准规则状态、规则类型、场景作用区域、运行实例状态和健康状态系统字典。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260522_001'")
    for dict_code, *_rest in DICT_TYPES:
        op.execute(
            f"""
            DELETE i
            FROM sys_dict_item i
            JOIN sys_dict_type t ON i.dict_type_id = t.id
            WHERE t.dict_code = '{dict_code}'
            """
        )
        op.execute(f"DELETE FROM sys_dict_type WHERE dict_code = '{dict_code}'")

    op.drop_constraint("uq_scene_map_project_standard_rule_rule_code", RULE_TABLE, type_="unique")
    op.drop_constraint(
        "uq_scene_map_project_scene_category_tertiary_category_code",
        TERTIARY_TABLE,
        type_="unique",
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_secondary_category_code",
        SECONDARY_TABLE,
        type_="unique",
    )
    op.drop_constraint(
        "uq_scene_map_project_scene_category_primary_category_code",
        PRIMARY_TABLE,
        type_="unique",
    )
    op.drop_column(RULE_TABLE, "rule_code")
    op.drop_column(TERTIARY_TABLE, "category_code")
    op.drop_column(SECONDARY_TABLE, "category_code")
    op.drop_column(PRIMARY_TABLE, "category_code")
    op.alter_column(
        PROJECT_TABLE,
        "project_code",
        existing_type=sa.String(length=64),
        existing_nullable=False,
        comment="项目编码",
    )
    op.drop_index("ix_scene_map_sys_business_code_sequence_scope", table_name=SEQUENCE_TABLE)
    op.drop_table(SEQUENCE_TABLE)


def _backfill_project_codes() -> None:
    op.execute("DROP TEMPORARY TABLE IF EXISTS tmp_project_business_codes")
    op.execute(
        """
        CREATE TEMPORARY TABLE tmp_project_business_codes AS
        SELECT
            ranked.id,
            ranked.scope_date,
            ranked.seq_value,
            CONCAT('PRJ-', ranked.scope_date, '-', LPAD(ranked.seq_value, 4, '0')) AS business_code
        FROM (
            SELECT
                id,
                DATE_FORMAT(COALESCE(created_at, NOW()), '%Y%m%d') AS scope_date,
                ROW_NUMBER() OVER (
                    PARTITION BY DATE_FORMAT(COALESCE(created_at, NOW()), '%Y%m%d')
                    ORDER BY created_at ASC, id ASC
                ) AS seq_value
            FROM scene_map_project
        ) ranked
        """
    )
    op.execute(
        """
        UPDATE scene_map_project p
        JOIN tmp_project_business_codes c ON p.id = c.id
        SET p.project_code = c.business_code
        """
    )


def _backfill_scene_category_codes() -> None:
    op.execute("DROP TEMPORARY TABLE IF EXISTS tmp_scene_primary_business_codes")
    op.execute(
        """
        CREATE TEMPORARY TABLE tmp_scene_primary_business_codes AS
        SELECT
            ranked.id,
            ranked.parent_code,
            ranked.scope_date,
            ranked.seq_value,
            CONCAT(ranked.parent_code, '.SCN1-', ranked.scope_date, '-', LPAD(ranked.seq_value, 4, '0')) AS business_code
        FROM (
            SELECT
                c.id,
                p.project_code AS parent_code,
                DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d') AS scope_date,
                ROW_NUMBER() OVER (
                    PARTITION BY p.project_code, DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d')
                    ORDER BY c.created_at ASC, c.id ASC
                ) AS seq_value
            FROM scene_map_project_scene_category_primary c
            JOIN scene_map_project p ON c.project_id = p.id
        ) ranked
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_primary c
        JOIN tmp_scene_primary_business_codes b ON c.id = b.id
        SET c.category_code = b.business_code
        """
    )

    op.execute("DROP TEMPORARY TABLE IF EXISTS tmp_scene_secondary_business_codes")
    op.execute(
        """
        CREATE TEMPORARY TABLE tmp_scene_secondary_business_codes AS
        SELECT
            ranked.id,
            ranked.parent_code,
            ranked.scope_date,
            ranked.seq_value,
            CONCAT(ranked.parent_code, '.SCN2-', ranked.scope_date, '-', LPAD(ranked.seq_value, 4, '0')) AS business_code
        FROM (
            SELECT
                c.id,
                p.project_code AS parent_code,
                DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d') AS scope_date,
                ROW_NUMBER() OVER (
                    PARTITION BY p.project_code, DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d')
                    ORDER BY c.created_at ASC, c.id ASC
                ) AS seq_value
            FROM scene_map_project_scene_category_secondary c
            JOIN scene_map_project_scene_category_primary parent ON c.primary_category_id = parent.id
            JOIN scene_map_project p ON parent.project_id = p.id
        ) ranked
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_secondary c
        JOIN tmp_scene_secondary_business_codes b ON c.id = b.id
        SET c.category_code = b.business_code
        """
    )

    op.execute("DROP TEMPORARY TABLE IF EXISTS tmp_scene_tertiary_business_codes")
    op.execute(
        """
        CREATE TEMPORARY TABLE tmp_scene_tertiary_business_codes AS
        SELECT
            ranked.id,
            ranked.parent_code,
            ranked.scope_date,
            ranked.seq_value,
            CONCAT(ranked.parent_code, '.SCN3-', ranked.scope_date, '-', LPAD(ranked.seq_value, 4, '0')) AS business_code
        FROM (
            SELECT
                c.id,
                p.project_code AS parent_code,
                DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d') AS scope_date,
                ROW_NUMBER() OVER (
                    PARTITION BY p.project_code, DATE_FORMAT(COALESCE(c.created_at, NOW()), '%Y%m%d')
                    ORDER BY c.created_at ASC, c.id ASC
                ) AS seq_value
            FROM scene_map_project_scene_category_tertiary c
            JOIN scene_map_project_scene_category_secondary secondary ON c.secondary_category_id = secondary.id
            JOIN scene_map_project_scene_category_primary primary_category ON secondary.primary_category_id = primary_category.id
            JOIN scene_map_project p ON primary_category.project_id = p.id
        ) ranked
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_scene_category_tertiary c
        JOIN tmp_scene_tertiary_business_codes b ON c.id = b.id
        SET c.category_code = b.business_code
        """
    )


def _backfill_standard_rule_codes() -> None:
    op.execute("DROP TEMPORARY TABLE IF EXISTS tmp_standard_rule_business_codes")
    op.execute(
        """
        CREATE TEMPORARY TABLE tmp_standard_rule_business_codes AS
        SELECT
            ranked.id,
            ranked.parent_code,
            ranked.scope_date,
            ranked.seq_value,
            CONCAT(ranked.parent_code, '.RULE-', ranked.scope_date, '-', LPAD(ranked.seq_value, 4, '0')) AS business_code
        FROM (
            SELECT
                r.id,
                p.project_code AS parent_code,
                DATE_FORMAT(COALESCE(r.created_at, NOW()), '%Y%m%d') AS scope_date,
                ROW_NUMBER() OVER (
                    PARTITION BY p.project_code, DATE_FORMAT(COALESCE(r.created_at, NOW()), '%Y%m%d')
                    ORDER BY r.created_at ASC, r.id ASC
                ) AS seq_value
            FROM scene_map_project_standard_rule r
            JOIN scene_map_project p ON r.project_id = p.id
        ) ranked
        """
    )
    op.execute(
        """
        UPDATE scene_map_project_standard_rule r
        JOIN tmp_standard_rule_business_codes b ON r.id = b.id
        SET r.rule_code = b.business_code
        """
    )


def _initialize_sequences() -> None:
    op.execute(
        f"""
        INSERT INTO {SEQUENCE_TABLE} (
            scope_type,
            scope_date,
            parent_code,
            current_value,
            created_at,
            updated_at
        )
        SELECT 'project', scope_date, '', MAX(seq_value), NOW(), NOW()
        FROM tmp_project_business_codes
        GROUP BY scope_date
        UNION ALL
        SELECT 'scene_category_primary', scope_date, parent_code, MAX(seq_value), NOW(), NOW()
        FROM tmp_scene_primary_business_codes
        GROUP BY scope_date, parent_code
        UNION ALL
        SELECT 'scene_category_secondary', scope_date, parent_code, MAX(seq_value), NOW(), NOW()
        FROM tmp_scene_secondary_business_codes
        GROUP BY scope_date, parent_code
        UNION ALL
        SELECT 'scene_category_tertiary', scope_date, parent_code, MAX(seq_value), NOW(), NOW()
        FROM tmp_scene_tertiary_business_codes
        GROUP BY scope_date, parent_code
        UNION ALL
        SELECT 'standard_rule', scope_date, parent_code, MAX(seq_value), NOW(), NOW()
        FROM tmp_standard_rule_business_codes
        GROUP BY scope_date, parent_code
        """
    )


def _drop_temp_tables() -> None:
    for table_name in (
        "tmp_standard_rule_business_codes",
        "tmp_scene_tertiary_business_codes",
        "tmp_scene_secondary_business_codes",
        "tmp_scene_primary_business_codes",
        "tmp_project_business_codes",
    ):
        op.execute(f"DROP TEMPORARY TABLE IF EXISTS {table_name}")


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
                '{dict_code}',
                '{dict_name}',
                '{description}',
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
                    '{item_value}',
                    '{item_label}',
                    {sort_order},
                    '{item_description}',
                    1,
                    0,
                    NOW(),
                    NOW()
                FROM sys_dict_type
                WHERE dict_code = '{dict_code}'
                """
            )
