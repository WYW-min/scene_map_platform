"""project data source semantic upgrade

Revision ID: 20260609_004
Revises: 20260609_003
Create Date: 2026-06-09 17:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260609_004"
down_revision: str | None = "20260609_003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_scm_project_data_source_type_name", table_name="scm_project_data_source")
    op.alter_column(
        "scm_project_data_source",
        "source_type",
        new_column_name="connection_code",
        existing_type=sa.String(length=32),
        type_=sa.String(length=64),
        existing_nullable=False,
        server_default="ck_local",
        comment="数据源连接编码",
    )
    op.alter_column(
        "scm_project_data_source",
        "source_table",
        new_column_name="source_identifier",
        existing_type=sa.String(length=160),
        existing_nullable=False,
        comment="外部数据源标识",
    )
    op.execute(
        """
        UPDATE scm_project_data_source
        SET connection_code = CASE
            WHEN connection_code = 'static' THEN 'static_local'
            WHEN connection_code = 'clickhouse' THEN 'ck_local'
            ELSE connection_code
        END
        """
    )
    op.create_index(
        "ix_scm_project_data_source_connection_name",
        "scm_project_data_source",
        ["connection_code", "source_name"],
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
            '20260609_004',
            '20260609_003',
            'project data source semantic upgrade',
            '将项目数据源字段 source_type/source_table 升级为 connection_code/source_identifier。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260609_004'")
    op.drop_index(
        "ix_scm_project_data_source_connection_name",
        table_name="scm_project_data_source",
    )
    op.execute(
        """
        UPDATE scm_project_data_source
        SET connection_code = CASE
            WHEN connection_code = 'static_local' THEN 'static'
            WHEN connection_code = 'ck_local' THEN 'clickhouse'
            ELSE connection_code
        END
        """
    )
    op.alter_column(
        "scm_project_data_source",
        "source_identifier",
        new_column_name="source_table",
        existing_type=sa.String(length=160),
        existing_nullable=False,
        comment="外部数据源表名",
    )
    op.alter_column(
        "scm_project_data_source",
        "connection_code",
        new_column_name="source_type",
        existing_type=sa.String(length=64),
        type_=sa.String(length=32),
        existing_nullable=False,
        server_default="clickhouse",
        comment="数据源类型",
    )
    op.create_index(
        "ix_scm_project_data_source_type_name",
        "scm_project_data_source",
        ["source_type", "source_name"],
    )

