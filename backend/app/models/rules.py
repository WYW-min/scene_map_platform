from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Computed,
    DateTime,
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


class StandardRule(Base):
    __tablename__ = "scene_map_project_standard_rule"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "active_rule_name",
            name="uq_scene_map_project_standard_rule_project_name",
        ),
        UniqueConstraint("rule_code", name="uq_scene_map_project_standard_rule_rule_code"),
        Index("ix_scene_map_project_standard_rule_project_status", "project_id", "status"),
        Index(
            "ix_scene_map_project_standard_rule_category",
            "tertiary_category_id",
            "status",
        ),
        Index("ix_scene_map_project_standard_rule_created", "created_at"),
        {"comment": "项目标准规则主体表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scene_map_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    tertiary_category_id: Mapped[int] = mapped_column(
        ForeignKey("scene_map_project_scene_category_tertiary.id", ondelete="RESTRICT"),
        nullable=False,
        comment="关联场景三级分类ID",
    )
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False, comment="标准规则业务编号")
    rule_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="标准规则名称")
    active_rule_name: Mapped[str | None] = mapped_column(
        String(120),
        Computed("case when `is_deleted` = 0 then `rule_name` else null end", persisted=True),
        nullable=True,
        comment="未删除标准规则名称，用于同项目唯一约束",
    )
    rule_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="规则类型：deterministic=确定性，non_deterministic=非确定性",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="规则状态：unpublished=未发布，active=生效中，offline=已下线",
    )
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("scene_map_project_standard_rule_version.id", ondelete="SET NULL"),
        nullable=True,
        comment="当前规则版本ID",
    )
    reference_text: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="参考数据或规则说明")
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment="软删除标识")
    published_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="最近发布人外部用户唯一标识",
    )
    published_by: Mapped[str] = mapped_column(String(80), default="", nullable=False, comment="最近发布人")
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最近发布时间")
    offline_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="最近下线人外部用户唯一标识",
    )
    offline_by: Mapped[str] = mapped_column(String(80), default="", nullable=False, comment="最近下线人")
    offline_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="最近下线时间")
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False, comment="创建人")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, comment="创建时间")
    updated_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="更新人外部用户唯一标识",
    )
    updated_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False, comment="更新人")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
        comment="更新时间",
    )


class StandardRuleVersion(Base):
    __tablename__ = "scene_map_project_standard_rule_version"
    __table_args__ = (
        UniqueConstraint(
            "rule_id",
            "version_no",
            name="uq_scene_map_project_standard_rule_version_no",
        ),
        Index("ix_scene_map_project_standard_rule_version_rule", "rule_id", "version_no"),
        {"comment": "项目标准规则版本快照表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    rule_id: Mapped[int] = mapped_column(
        ForeignKey("scene_map_project_standard_rule.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联标准规则主体ID",
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, comment="版本序号，从1开始")
    version_label: Mapped[str] = mapped_column(String(32), nullable=False, comment="版本展示号，例如V1.0")
    rule_items_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        nullable=False,
        comment="规则项不可变快照JSON",
    )
    edited_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="编辑人外部用户唯一标识",
    )
    edited_by: Mapped[str] = mapped_column(String(80), default="system", nullable=False, comment="编辑人")
    edited_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, comment="编辑时间")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, comment="创建时间")


class StandardRuleItem(Base):
    __tablename__ = "scene_map_project_standard_rule_item"
    __table_args__ = (
        UniqueConstraint(
            "rule_version_id",
            "sort_order",
            name="uq_scene_map_project_standard_rule_item_sort",
        ),
        Index("ix_scene_map_project_standard_rule_item_version", "rule_version_id", "sort_order"),
        Index("ix_scene_map_project_standard_rule_item_field", "source_field_name"),
        {"comment": "项目标准规则项表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="主键ID")
    rule_version_id: Mapped[int] = mapped_column(
        ForeignKey("scene_map_project_standard_rule_version.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联规则版本ID",
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, comment="规则项排序，从1开始")
    source_field_name: Mapped[str] = mapped_column(String(120), nullable=False, comment="外部数据源字段名")
    field_type: Mapped[str] = mapped_column(String(64), nullable=False, comment="字段类型")
    field_label: Mapped[str] = mapped_column(String(120), default="", nullable=False, comment="字段展示名称")
    operator: Mapped[str] = mapped_column(String(32), nullable=False, comment="规则项操作符")
    compare_value: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="比较值")
    compare_value_end: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="介于类操作符结束值")
    weight: Mapped[int] = mapped_column(Integer, nullable=False, comment="规则项权重，0到100")
    logic_relation: Mapped[str] = mapped_column(
        String(16),
        default="",
        nullable=False,
        comment="与下一条规则项的连接关系：and=且，or=或，空=无",
    )
    remark: Mapped[str] = mapped_column(Text, default="", nullable=False, comment="备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, comment="创建时间")
