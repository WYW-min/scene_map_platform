"""add audit operation log and runtime instance log

Revision ID: 20260515_005
Revises: 20260515_004
Create Date: 2026-05-15 16:20:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260515_005"
down_revision: str | None = "20260515_004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_operation_log",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("request_id", sa.String(length=64), nullable=False, comment="请求ID"),
        sa.Column("module_code", sa.String(length=64), nullable=False, comment="业务模块编码"),
        sa.Column("module_name", sa.String(length=120), nullable=False, comment="业务模块名称"),
        sa.Column("operation_code", sa.String(length=64), nullable=False, comment="操作编码"),
        sa.Column("operation_name", sa.String(length=120), nullable=False, comment="操作名称"),
        sa.Column("operation_type", sa.String(length=32), nullable=False, comment="操作类型"),
        sa.Column("target_type", sa.String(length=64), nullable=False, comment="操作对象类型"),
        sa.Column("target_id", sa.String(length=64), nullable=False, comment="操作对象ID"),
        sa.Column("target_code", sa.String(length=128), nullable=False, comment="操作对象编码"),
        sa.Column("target_name", sa.String(length=255), nullable=False, comment="操作对象名称"),
        sa.Column("project_id", sa.Integer(), nullable=True, comment="归属项目ID"),
        sa.Column("project_code", sa.String(length=64), nullable=False, comment="归属项目编码"),
        sa.Column("project_name", sa.String(length=120), nullable=False, comment="归属项目名称"),
        sa.Column("actor_id", sa.String(length=128), nullable=False, comment="操作人ID"),
        sa.Column("actor_uid", sa.String(length=128), nullable=False, comment="操作人外部UID"),
        sa.Column("actor_name", sa.String(length=120), nullable=False, comment="操作人名称"),
        sa.Column(
            "actor_role_codes", sa.Text(), nullable=False, comment="操作人角色编码，按逗号分隔"
        ),
        sa.Column("result", sa.String(length=32), nullable=False, comment="操作结果"),
        sa.Column("error_code", sa.String(length=64), nullable=False, comment="错误编码"),
        sa.Column("error_message", sa.Text(), nullable=False, comment="错误信息"),
        sa.Column("client_ip", sa.String(length=64), nullable=False, comment="客户端IP"),
        sa.Column("user_agent", sa.String(length=500), nullable=False, comment="客户端User-Agent"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.PrimaryKeyConstraint("id"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="业务操作审计日志表",
    )
    op.create_index("ix_audit_operation_log_created_at", "audit_operation_log", ["created_at"])
    op.create_index(
        "ix_audit_operation_log_module_operation",
        "audit_operation_log",
        ["module_code", "operation_code"],
    )
    op.create_index(
        "ix_audit_operation_log_target",
        "audit_operation_log",
        ["target_type", "target_id"],
    )
    op.create_index("ix_audit_operation_log_project", "audit_operation_log", ["project_id"])
    op.create_index("ix_audit_operation_log_actor", "audit_operation_log", ["actor_id"])

    op.create_table(
        "sys_log_runtime_instance",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("env", sa.String(length=32), nullable=False, comment="运行环境"),
        sa.Column("run_id", sa.String(length=64), nullable=False, comment="本次运行唯一标识"),
        sa.Column("service_name", sa.String(length=64), nullable=False, comment="服务名称"),
        sa.Column("service_role", sa.String(length=64), nullable=False, comment="服务角色"),
        sa.Column("version", sa.String(length=64), nullable=False, comment="服务版本"),
        sa.Column("git_commit", sa.String(length=64), nullable=False, comment="Git提交号"),
        sa.Column("host_name", sa.String(length=128), nullable=False, comment="主机名"),
        sa.Column("process_id", sa.Integer(), nullable=True, comment="进程ID"),
        sa.Column("container_id", sa.String(length=128), nullable=False, comment="容器ID"),
        sa.Column("status", sa.String(length=32), nullable=False, comment="实例状态"),
        sa.Column("started_at", sa.DateTime(), nullable=False, comment="启动时间"),
        sa.Column("stopped_at", sa.DateTime(), nullable=True, comment="停止时间"),
        sa.Column("last_heartbeat_at", sa.DateTime(), nullable=False, comment="最近心跳时间"),
        sa.Column("heartbeat_expires_at", sa.DateTime(), nullable=False, comment="心跳过期时间"),
        sa.Column(
            "last_health_status", sa.String(length=32), nullable=False, comment="最近健康状态"
        ),
        sa.Column("last_error_message", sa.Text(), nullable=False, comment="最近错误信息"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "env", "service_name", "run_id", name="uq_sys_log_runtime_instance_run"
        ),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        comment="系统运行实例表",
    )
    op.create_index(
        "ix_sys_log_runtime_instance_env_service",
        "sys_log_runtime_instance",
        ["env", "service_name", "status"],
    )
    op.create_index(
        "ix_sys_log_runtime_instance_started_at",
        "sys_log_runtime_instance",
        ["started_at"],
    )
    op.create_index(
        "ix_sys_log_runtime_instance_heartbeat",
        "sys_log_runtime_instance",
        ["heartbeat_expires_at"],
    )
    op.execute(
        """
        CREATE VIEW sys_log_runtime_instance_view AS
        SELECT
            id,
            env,
            run_id,
            service_name,
            service_role,
            version,
            git_commit,
            host_name,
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
            '20260515_005',
            '20260515_004',
            '新增审计日志与运行实例日志',
            '创建 audit_operation_log 业务操作审计日志表、sys_log_runtime_instance 系统运行实例表及 sys_log_runtime_instance_view 查询视图；运行实例表用于记录服务启动、停止、心跳和查询时 stale 推断，是否写入由 runtime.runtime_instance.enabled 配置控制。',
            NOW()
        )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM alembic_migration_log WHERE revision = '20260515_005'")
    op.execute("DROP VIEW IF EXISTS sys_log_runtime_instance_view")
    op.drop_index("ix_sys_log_runtime_instance_heartbeat", table_name="sys_log_runtime_instance")
    op.drop_index("ix_sys_log_runtime_instance_started_at", table_name="sys_log_runtime_instance")
    op.drop_index("ix_sys_log_runtime_instance_env_service", table_name="sys_log_runtime_instance")
    op.drop_table("sys_log_runtime_instance")
    op.drop_index("ix_audit_operation_log_actor", table_name="audit_operation_log")
    op.drop_index("ix_audit_operation_log_project", table_name="audit_operation_log")
    op.drop_index("ix_audit_operation_log_target", table_name="audit_operation_log")
    op.drop_index("ix_audit_operation_log_module_operation", table_name="audit_operation_log")
    op.drop_index("ix_audit_operation_log_created_at", table_name="audit_operation_log")
    op.drop_table("audit_operation_log")
