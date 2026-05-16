"""remove runtime instance version columns

Revision ID: 20260515_006
Revises: 20260515_005
Create Date: 2026-05-16 19:45:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260515_006"
down_revision: str | None = "20260515_005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_runtime_instance_view(*, include_version_columns: bool = False) -> None:
    version_columns = ""
    if include_version_columns:
        version_columns = """
            version,
            git_commit,
"""
    op.execute(
        f"""
        CREATE VIEW sys_log_runtime_instance_view AS
        SELECT
            id,
            env,
            run_id,
            service_name,
            service_role,
{version_columns}            host_name,
            process_id,
            container_id,
            status,
            CASE
                WHEN status = 'running' AND heartbeat_expires_at < NOW(6) THEN 'stale'
                ELSE status
            END AS effective_status,
            started_at,
            stopped_at,
            last_heartbeat_at,
            heartbeat_expires_at,
            CASE
                WHEN status = 'running' AND heartbeat_expires_at < NOW(6) THEN 1
                ELSE 0
            END AS is_heartbeat_expired,
            TIMESTAMPDIFF(SECOND, last_heartbeat_at, NOW(6)) AS heartbeat_age_seconds,
            last_health_status,
            last_error_message,
            created_at,
            updated_at
        FROM sys_log_runtime_instance
        """
    )


def upgrade() -> None:
    op.execute("DROP VIEW IF EXISTS sys_log_runtime_instance_view")
    op.drop_column("sys_log_runtime_instance", "git_commit")
    op.drop_column("sys_log_runtime_instance", "version")
    _create_runtime_instance_view()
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
            '20260515_006',
            '20260515_005',
            '移除运行实例版本字段',
            CONCAT(
                '从 sys_log_runtime_instance 移除 version 与 git_commit 字段；',
                '当前发布链路不稳定注入版本号或提交号。'
            ),
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_006'")
    op.execute("DROP VIEW IF EXISTS sys_log_runtime_instance_view")
    op.add_column(
        "sys_log_runtime_instance",
        sa.Column(
            "version",
            sa.String(length=64),
            nullable=False,
            server_default="",
            comment="服务版本",
        ),
    )
    op.add_column(
        "sys_log_runtime_instance",
        sa.Column(
            "git_commit",
            sa.String(length=64),
            nullable=False,
            server_default="",
            comment="Git提交号",
        ),
    )
    op.alter_column("sys_log_runtime_instance", "version", server_default=None)
    op.alter_column("sys_log_runtime_instance", "git_commit", server_default=None)
    _create_runtime_instance_view(include_version_columns=True)
