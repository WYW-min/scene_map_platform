from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.time import utc_now


class AnnotationBatch(Base):
    __tablename__ = "scm_annotation_batch"
    __table_args__ = (
        UniqueConstraint("batch_code", name="uq_scm_annotation_batch_batch_code"),
        Index("ix_scm_annotation_batch_project_status", "project_id", "status"),
        Index("ix_scm_annotation_batch_project_created", "project_id", "created_at"),
        {"comment": "数据标注批次表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    batch_code: Mapped[str] = mapped_column(String(80), nullable=False, comment="批次业务编号")
    batch_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="批次名称")
    description: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="业务描述")
    limit_count: Mapped[int] = mapped_column(Integer, nullable=False, comment="抽取条数")
    status: Mapped[str] = mapped_column(String(32), nullable=False, comment="批次状态")
    task_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="任务总数")
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="创建人ID"
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="更新人ID"
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="更新人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )
    published_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="发布人ID"
    )
    published_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="发布人"
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="发布时间"
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="标注完成时间"
    )
    quality_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="质检完成时间"
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="关闭时间")


class AnnotationBatchCondition(Base):
    __tablename__ = "scm_annotation_batch_condition"
    __table_args__ = (
        Index(
            "ix_scm_annotation_batch_condition_batch_type",
            "batch_id",
            "condition_type",
            "sort_order",
        ),
        {"comment": "标注批次样本筛选和任务分配条件表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联批次ID",
    )
    condition_type: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="条件类型：sample/assignment"
    )
    source_field_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="数据源字段名"
    )
    field_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="字段类型")
    operator: Mapped[str] = mapped_column(String(32), nullable=False, comment="操作符")
    filter_value: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="筛选值")
    filter_value_end: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="筛选结束值"
    )
    logic_relation: Mapped[str] = mapped_column(
        String(16), default="and", nullable=False, comment="连接关系"
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, comment="排序号")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )


class AnnotationTask(Base):
    __tablename__ = "scm_annotation_batch_task"
    __table_args__ = (
        UniqueConstraint("task_code", name="uq_scm_annotation_batch_task_task_code"),
        UniqueConstraint(
            "batch_id", "source_sample_id", name="uq_scm_annotation_batch_task_batch_sample"
        ),
        Index("ix_scm_annotation_batch_task_batch_status", "batch_id", "status"),
        Index("ix_scm_annotation_batch_task_handler", "current_handler_id", "status"),
        {"comment": "数据标注任务表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联批次ID",
    )
    task_code: Mapped[str] = mapped_column(String(120), nullable=False, comment="标注任务业务编号")
    source_type: Mapped[str] = mapped_column(
        String(32), default="static", nullable=False, comment="样本来源类型"
    )
    source_name: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="样本来源名称"
    )
    source_table: Mapped[str] = mapped_column(
        String(160), default="", nullable=False, comment="样本来源表"
    )
    source_sample_id: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="原始样本主键"
    )
    sample_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, comment="样本字段快照"
    )
    prediction_result: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="预测结果"
    )
    prediction_method: Mapped[str] = mapped_column(
        String(32), default="", nullable=False, comment="预测方式"
    )
    predicted_level_2: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="预测二级分类"
    )
    predicted_level_3: Mapped[str] = mapped_column(
        String(120), default="", nullable=False, comment="预测三级分类"
    )
    current_handler_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="当前处理人ID"
    )
    current_handler: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="当前处理人"
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, comment="任务状态")
    current_result_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="当前有效标注结果ID"
    )
    task_version: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="任务版本号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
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


class AnnotationTaskAssignment(Base):
    __tablename__ = "scm_annotation_task_assignment"
    __table_args__ = (
        Index("ix_scm_annotation_task_assignment_task", "task_id", "operated_at"),
        Index("ix_scm_annotation_task_assignment_batch", "batch_id", "operated_at"),
        {"comment": "数据标注任务分配转交记录表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    task_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch_task.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联任务ID",
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联批次ID",
    )
    from_handler_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="原处理人ID"
    )
    from_handler: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="原处理人"
    )
    to_handler_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="新处理人ID"
    )
    to_handler: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="新处理人"
    )
    operation_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="操作类型")
    operated_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="操作人ID"
    )
    operated_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="操作人"
    )
    operated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="操作时间"
    )


class AnnotationTaskResult(Base):
    __tablename__ = "scm_annotation_task_result"
    __table_args__ = (
        Index("ix_scm_annotation_task_result_task_current", "task_id", "is_current"),
        Index("ix_scm_annotation_task_result_batch_result", "batch_id", "result_code"),
        {"comment": "数据标注结果记录表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    task_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch_task.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联任务ID",
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联批次ID",
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project_annotation_item.id", ondelete="RESTRICT"),
        nullable=False,
        comment="关联标注项ID",
    )
    result_option_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project_annotation_result_option.id", ondelete="RESTRICT"),
        nullable=False,
        comment="关联标注结果选项ID",
    )
    result_code: Mapped[str] = mapped_column(String(80), nullable=False, comment="标注结果编码")
    result_name: Mapped[str] = mapped_column(String(80), nullable=False, comment="标注结果名称")
    annotated_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="标注人ID"
    )
    annotated_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="标注人"
    )
    annotated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="标注时间"
    )
    remark: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="备注")
    is_current: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, comment="是否当前有效记录"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )


class AnnotationQualitySnapshot(Base):
    __tablename__ = "scm_annotation_quality_snapshot"
    __table_args__ = (
        Index("ix_scm_annotation_quality_snapshot_batch", "batch_id", "id"),
        Index("ix_scm_annotation_quality_snapshot_operated", "operated_at"),
        {"comment": "标注批次质检结果快照表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("scm_annotation_batch.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联批次ID",
    )
    batch_code: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="批次业务编号"
    )
    quality_result: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="批次级质检结果"
    )
    package_total: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="质检包数量"
    )
    reviewed_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="已质检数量"
    )
    pass_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="单条质检通过数量"
    )
    fail_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, comment="单条质检不通过数量"
    )
    pass_rate: Mapped[float] = mapped_column(
        Float, default=0, nullable=False, comment="单条质检合格率"
    )
    remark: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="质检备注")
    display_fields: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, comment="展示字段快照"
    )
    items: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, comment="质检包明细快照"
    )
    operated_by_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="质检操作人ID"
    )
    operated_by: Mapped[str] = mapped_column(
        String(80), default="", nullable=False, comment="质检操作人"
    )
    operated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="质检操作时间"
    )
