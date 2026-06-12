"""add project data display config

Revision ID: 20260604_001
Revises: 20260602_001
Create Date: 2026-06-04 10:30:00
"""

from __future__ import annotations

from collections.abc import Sequence
import json

import sqlalchemy as sa
from alembic import context, op

revision: str = "20260604_001"
down_revision: str | None = "20260602_001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DISPLAY_MODULES = [
    "overview_pie",
    "batch_completion",
    "batch_recognition_accuracy",
    "batch_annotation_item_accuracy",
]
POSITIVE_CODE_HINTS = {"pass", "passed", "success", "true", "1", "通过", "合格", "正确", "命中"}
POSITIVE_NAME_HINTS = {"通过", "合格", "正确", "命中", "是", "准确", "正样本"}


def upgrade() -> None:
    op.create_table(
        "scm_project_data_display_config",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
        sa.Column("display_modules", sa.JSON(), nullable=False, comment="启用的数据概览展示模块"),
        sa.Column(
            "positive_result_codes",
            sa.JSON(),
            nullable=False,
            comment="用于识别准确率统计的准确标注结果编码",
        ),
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
        sa.ForeignKeyConstraint(["project_id"], ["scm_project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_scm_project_data_display_config_project"),
        comment="项目数据概览展示配置表",
    )
    op.create_table(
        "scm_project_coverage_condition",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("project_id", sa.Integer(), nullable=False, comment="关联项目ID"),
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
            server_default=sa.text("CURRENT_TIMESTAMP"),
            comment="创建时间",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["scm_project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        comment="项目数据概览覆盖样本条件表",
    )
    op.create_index(
        "ix_scm_project_coverage_condition_project_sort",
        "scm_project_coverage_condition",
        ["project_id", "sort_order"],
    )
    if context.is_offline_mode():
        _backfill_display_config_offline()
    else:
        _backfill_display_config()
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
            '20260604_001',
            '20260602_001',
            'add project data display config',
            '新增项目数据展示配置与覆盖样本条件，用于数据概览通用化统计。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_scm_project_coverage_condition_project_sort",
        table_name="scm_project_coverage_condition",
    )
    op.drop_table("scm_project_coverage_condition")
    op.drop_table("scm_project_data_display_config")
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260604_001'")


def _backfill_display_config() -> None:
    conn = op.get_bind()
    projects = conn.execute(sa.text("SELECT id FROM scm_project")).mappings().all()
    for project in projects:
        options = (
            conn.execute(
                sa.text(
                    """
                SELECT result_code, result_name
                FROM scm_project_annotation_result_option
                WHERE project_id = :project_id
                  AND is_deleted = 0
                ORDER BY sort_order ASC, id ASC
                """
                ),
                {"project_id": project["id"]},
            )
            .mappings()
            .all()
        )
        positive_codes = [
            item["result_code"]
            for item in options
            if _is_positive_result(item["result_code"], item["result_name"])
        ]
        if not positive_codes and options:
            positive_codes = [options[0]["result_code"]]
        conn.execute(
            sa.text(
                """
                INSERT INTO scm_project_data_display_config (
                    project_id,
                    display_modules,
                    positive_result_codes,
                    created_at,
                    updated_at
                )
                VALUES (
                    :project_id,
                    :display_modules,
                    :positive_result_codes,
                    NOW(),
                    NOW()
                )
                """
            ),
            {
                "project_id": project["id"],
                "display_modules": json.dumps(DISPLAY_MODULES, ensure_ascii=False),
                "positive_result_codes": json.dumps(positive_codes, ensure_ascii=False),
            },
        )


def _backfill_display_config_offline() -> None:
    display_modules_sql = ", ".join(_sql_string_literal(item) for item in DISPLAY_MODULES)
    positive_code_hints_sql = ", ".join(
        _sql_string_literal(item) for item in sorted(POSITIVE_CODE_HINTS)
    )
    positive_name_hints_sql = ", ".join(
        _sql_string_literal(item) for item in sorted(POSITIVE_NAME_HINTS)
    )
    op.execute(
        f"""
        INSERT INTO scm_project_data_display_config (
            project_id,
            display_modules,
            positive_result_codes,
            created_at,
            updated_at
        )
        SELECT
            project.id,
            JSON_ARRAY({display_modules_sql}),
            CASE
                WHEN EXISTS (
                    SELECT 1
                    FROM scm_project_annotation_result_option result_option
                    WHERE result_option.project_id = project.id
                      AND result_option.is_deleted = 0
                      AND (
                          LOWER(TRIM(result_option.result_code)) IN ({positive_code_hints_sql})
                          OR TRIM(result_option.result_name) IN ({positive_name_hints_sql})
                      )
                ) THEN (
                    SELECT JSON_ARRAYAGG(result_option.result_code)
                    FROM scm_project_annotation_result_option result_option
                    WHERE result_option.project_id = project.id
                      AND result_option.is_deleted = 0
                      AND (
                          LOWER(TRIM(result_option.result_code)) IN ({positive_code_hints_sql})
                          OR TRIM(result_option.result_name) IN ({positive_name_hints_sql})
                      )
                )
                WHEN EXISTS (
                    SELECT 1
                    FROM scm_project_annotation_result_option result_option
                    WHERE result_option.project_id = project.id
                      AND result_option.is_deleted = 0
                ) THEN JSON_ARRAY((
                    SELECT result_option.result_code
                    FROM scm_project_annotation_result_option result_option
                    WHERE result_option.project_id = project.id
                      AND result_option.is_deleted = 0
                    ORDER BY result_option.sort_order ASC, result_option.id ASC
                    LIMIT 1
                ))
                ELSE JSON_ARRAY()
            END,
            NOW(),
            NOW()
        FROM scm_project project
        """
    )


def _sql_string_literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def _is_positive_result(result_code: str, result_name: str) -> bool:
    clean_code = str(result_code or "").strip().casefold()
    clean_name = str(result_name or "").strip()
    return clean_code in POSITIVE_CODE_HINTS or clean_name in POSITIVE_NAME_HINTS
