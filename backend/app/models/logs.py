from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.domains.enums import AuditOperationResult
from app.models.time import utc_now


class AuditOperationLog(Base):
    __tablename__ = "audit_operation_log"
    __table_args__ = (
        Index("ix_audit_operation_log_created_at", "created_at"),
        Index("ix_audit_operation_log_module_operation", "module_code", "operation_code"),
        Index("ix_audit_operation_log_target", "target_type", "target_id"),
        Index("ix_audit_operation_log_project", "project_id"),
        Index("ix_audit_operation_log_actor", "actor_id"),
        {"comment": "业务操作审计日志表"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True, comment="主键ID"
    )
    request_id: Mapped[str] = mapped_column(
        String(64), default="", nullable=False, comment="请求ID"
    )
    module_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="业务模块编码")
    module_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="业务模块名称")
    operation_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="操作编码")
    operation_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="操作名称")
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="操作类型")
    target_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="操作对象类型")
    target_id: Mapped[str] = mapped_column(
        String(64), default="", nullable=False, comment="操作对象ID"
    )
    target_code: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="操作对象编码"
    )
    target_name: Mapped[str] = mapped_column(
        String(255), default="", nullable=False, comment="操作对象名称"
    )
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="归属项目ID")
    project_code: Mapped[str] = mapped_column(
        String(64), default="", nullable=False, comment="归属项目编码"
    )
    project_name: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="归属项目名称"
    )
    actor_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="操作人ID"
    )
    actor_uid: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="操作人外部UID"
    )
    actor_name: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="操作人名称"
    )
    actor_role_codes: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="操作人角色编码，按逗号分隔"
    )
    result: Mapped[str] = mapped_column(
        String(32),
        default=AuditOperationResult.SUCCESS.value,
        nullable=False,
        comment="操作结果",
    )
    error_code: Mapped[str] = mapped_column(
        String(64), default="", nullable=False, comment="错误编码"
    )
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="错误信息")
    client_ip: Mapped[str] = mapped_column(
        String(64), default="", nullable=False, comment="客户端IP"
    )
    user_agent: Mapped[str] = mapped_column(
        String(500), default="", nullable=False, comment="客户端User-Agent"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        nullable=False,
        comment="创建时间",
    )


class SysLogRuntimeInstance(Base):
    __tablename__ = "sys_log_runtime_instance"
    __table_args__ = (
        UniqueConstraint("env", "service_name", "run_id", name="uq_sys_log_runtime_instance_run"),
        Index("ix_sys_log_runtime_instance_env_service", "env", "service_name", "status"),
        Index("ix_sys_log_runtime_instance_started_at", "started_at"),
        Index("ix_sys_log_runtime_instance_heartbeat", "heartbeat_expires_at"),
        {"comment": "系统运行实例表"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True, comment="主键ID"
    )
    env: Mapped[str] = mapped_column(String(32), nullable=False, comment="运行环境")
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, comment="本次运行唯一标识")
    service_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="服务名称")
    service_role: Mapped[str] = mapped_column(String(64), nullable=False, comment="服务角色")
    host_name: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="主机名"
    )
    process_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="进程ID")
    container_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="容器ID"
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, comment="实例状态")
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="启动时间")
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="停止时间")
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="最近心跳时间"
    )
    heartbeat_expires_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="心跳过期时间"
    )
    last_health_status: Mapped[str] = mapped_column(
        String(32), default="unknown", nullable=False, comment="最近健康状态"
    )
    last_error_message: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="最近错误信息"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        nullable=False,
        comment="创建时间",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )
