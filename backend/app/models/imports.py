from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.time import utc_now


class ImportJob(Base):
    __tablename__ = "scm_import_job"
    __table_args__ = (
        UniqueConstraint("job_code", name="uq_scm_import_job_code"),
        Index("ix_scm_import_job_type_status", "import_type", "status"),
        Index("ix_scm_import_job_project", "project_id"),
        Index("ix_scm_import_job_created", "created_at"),
        {"comment": "通用导入任务表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    job_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="导入任务业务编号")
    import_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="导入类型：scene_category=场景分类，standard_rule=标准规则",
    )
    project_id: Mapped[int] = mapped_column(Integer, nullable=False, comment="归属项目ID")
    source_filename: Mapped[str] = mapped_column(
        String(255), default="", nullable=False, comment="源文件名称"
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, comment="导入任务状态")
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="总行数")
    valid_rows: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="校验通过行数"
    )
    processed_rows: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="已处理行数"
    )
    succeeded_rows: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="已成功写入行数"
    )
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="错误数量")
    warning_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="警告数量"
    )
    errors: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, comment="校验或写入错误明细"
    )
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, comment="校验警告明细"
    )
    result_summary: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, comment="导入结果摘要"
    )
    message: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="任务提示信息")
    created_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="创建人外部用户唯一标识"
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="创建人"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="更新人外部用户唯一标识"
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="更新人"
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="开始写入时间"
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="完成时间"
    )
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="请求取消时间"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )


class ImportJobItem(Base):
    __tablename__ = "scm_import_job_item"
    __table_args__ = (
        UniqueConstraint("job_id", "item_order", name="uq_scm_import_job_item_order"),
        Index("ix_scm_import_job_item_job", "job_id", "item_order"),
        {"comment": "通用导入任务明细表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    job_id: Mapped[int] = mapped_column(
        ForeignKey("scm_import_job.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联导入任务ID",
    )
    item_order: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="任务内排序号，从1开始"
    )
    source_row_number: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="Excel源行号"
    )
    status: Mapped[str] = mapped_column(
        String(32), default="validated", nullable=False, comment="明细处理状态"
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, comment="规范化后的行数据"
    )
    error_message: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="明细处理错误"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )
