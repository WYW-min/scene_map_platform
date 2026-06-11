from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.time import utc_now


class AuthUserSnapshot(Base):
    __tablename__ = "scm_auth_user_snapshot"
    __table_args__ = (
        UniqueConstraint("provider", "external_uid", name="uq_scm_auth_user_snapshot_uid"),
        Index("ix_scm_auth_user_snapshot_provider_name", "provider", "display_name"),
        {"comment": "认证中心应用用户快照表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    provider: Mapped[str] = mapped_column(String(32), nullable=False, comment="认证适配器")
    external_uid: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="外部用户唯一标识"
    )
    username: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="外部登录名"
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="用户展示名称")
    title: Mapped[str] = mapped_column(String(120), default="", nullable=False, comment="岗位名称")
    department_name: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
        comment="外部部门名称列表，按换行分隔保存",
    )
    avatar: Mapped[str] = mapped_column(String(500), default="", nullable=False, comment="头像地址")
    email: Mapped[str] = mapped_column(String(160), default="", nullable=False, comment="邮箱")
    phone: Mapped[str] = mapped_column(String(64), default="", nullable=False, comment="手机号")
    dingtalk_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="钉钉ID"
    )
    beisen_user_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="北森用户ID"
    )
    beisen_job_number: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="北森工号",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, comment="快照是否有效"
    )
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="最近同步时间"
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
