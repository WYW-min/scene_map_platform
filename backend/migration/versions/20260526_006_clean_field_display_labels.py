"""clean field display labels

Revision ID: 20260526_006
Revises: 20260526_005
Create Date: 2026-05-26 18:15:00
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "20260526_006"
down_revision: str | None = "20260526_005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FIELD_TYPE_SUFFIX_PATTERN = re.compile(
    r"\s*[（(]\s*"
    r"(?:string|str|int|integer|bigint|smallint|tinyint|uint\d*|int\d*|float|double|"
    r"decimal(?:\s*\(\s*\d+\s*,\s*\d+\s*\))?|numeric|number|date|datetime|timestamp|bool|boolean)"
    r"\s*[）)]\s*$",
    re.IGNORECASE,
)

LABEL_COLUMNS = (
    ("scm_project_data_source_field_snapshot", "default_label"),
    ("scm_project_display_field", "display_alias"),
    ("scm_project_annotation_item", "item_alias"),
    ("scm_standard_rule_item", "field_label"),
)

SQL_FIELD_TYPE_SUFFIX_PATTERN = (
    r"[[:space:]]*[（(][[:space:]]*"
    r"(string|str|int|integer|bigint|smallint|tinyint|uint[0-9]*|int[0-9]*|float|double|"
    r"decimal([[:space:]]*\\([[:space:]]*[0-9]+[[:space:]]*,[[:space:]]*[0-9]+[[:space:]]*\\))?|"
    r"numeric|number|date|datetime|timestamp|bool|boolean)"
    r"[[:space:]]*[）)]$"
)


def upgrade() -> None:
    if context.is_offline_mode():
        _upgrade_offline()
    else:
        _upgrade_online()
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
            '20260526_006',
            '20260526_005',
            '清理字段展示名类型后缀',
            '清理项目展示字段、标注项、字段快照和标准规则项字段标签中误带的数据类型后缀。',
            NOW()
        )
        """
    )


def _upgrade_online() -> None:
    bind = op.get_bind()
    for table_name, label_column in LABEL_COLUMNS:
        rows = bind.execute(
            sa.text(
                f"""
                SELECT id, source_field_name, {label_column} AS label_value
                FROM {table_name}
                WHERE {label_column} IS NOT NULL
                """
            )
        ).mappings()
        for row in rows:
            clean_value = _clean_field_display_name(row["label_value"], row["source_field_name"])
            if clean_value != str(row["label_value"]).strip():
                bind.execute(
                    sa.text(
                        f"""
                        UPDATE {table_name}
                        SET {label_column} = :label_value
                        WHERE id = :row_id
                        """
                    ),
                    {"label_value": clean_value, "row_id": row["id"]},
                )


def _upgrade_offline() -> None:
    for table_name, label_column in LABEL_COLUMNS:
        op.execute(
            f"""
            UPDATE {table_name}
            SET {label_column} = COALESCE(
                NULLIF(TRIM(REGEXP_REPLACE({label_column}, '{SQL_FIELD_TYPE_SUFFIX_PATTERN}', '', 1, 0, 'i')), ''),
                source_field_name
            )
            WHERE {label_column} IS NOT NULL
              AND {label_column} REGEXP '{SQL_FIELD_TYPE_SUFFIX_PATTERN}'
            """
        )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260526_006'")


def _clean_field_display_name(value: object, fallback: object) -> str:
    clean = FIELD_TYPE_SUFFIX_PATTERN.sub("", str(value or "").strip()).strip()
    return clean or str(fallback or "").strip()
