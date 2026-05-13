from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SysDictType(Base):
    __tablename__ = "sys_dict_type"
    __table_args__ = (
        UniqueConstraint("dict_code", name="uq_sys_dict_type_code"),
        {"comment": "系统字典类型表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    dict_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="字典编码")
    dict_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="字典名称")
    description: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="字典说明")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="是否启用")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False, comment="更新时间"
    )


class SysDictItem(Base):
    __tablename__ = "sys_dict_item"
    __table_args__ = (
        UniqueConstraint("dict_type_id", "item_value", name="uq_sys_dict_item_type_value"),
        Index("ix_sys_dict_item_type_sort", "dict_type_id", "sort_order"),
        {"comment": "系统字典项表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    dict_type_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dict_type.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联字典类型ID",
    )
    item_value: Mapped[str] = mapped_column(String(64), nullable=False, comment="字典项值")
    item_label: Mapped[str] = mapped_column(String(120), nullable=False, comment="字典项展示名称")
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False, comment="排序号")
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False, comment="字典项说明")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="是否启用")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment="软删除标识")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False, comment="更新时间"
    )
