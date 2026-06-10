from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.time import utc_now


class Project(Base):
    __tablename__ = "scm_project"
    __table_args__ = (
        UniqueConstraint("project_code", name="uq_scm_project_project_code"),
        UniqueConstraint("active_project_name", name="uq_scm_project_active_name"),
        Index("ix_scm_project_status_owner", "status", "owner_name"),
        {"comment": "项目信息主表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_code: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="项目业务编号"
    )
    project_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="项目名称"
    )
    active_project_name: Mapped[str | None] = mapped_column(
        String(80),
        Computed(
            "case when `is_deleted` = 0 then `project_name` else null end",
            persisted=True,
        ),
        nullable=True,
        comment="未删除项目名称，用于活动项目唯一约束",
    )
    owner_id: Mapped[str] = mapped_column(
        String(128), default="", nullable=False, comment="项目负责人ID"
    )
    owner_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="项目负责人姓名"
    )
    start_date: Mapped[date] = mapped_column(
        Date, nullable=False, comment="项目开始日期"
    )
    end_date: Mapped[date] = mapped_column(Date, nullable=False, comment="项目结束日期")
    description: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="项目描述"
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="enabled",
        nullable=False,
        comment="项目业务状态：enabled=启用，disabled=停用；删除由 is_deleted 表示",
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="更新人外部用户唯一标识",
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="更新人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class DataSource(Base):
    __tablename__ = "scm_project_data_source"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_scm_project_data_source_project"),
        Index(
            "ix_scm_project_data_source_connection_name",
            "connection_code",
            "source_name",
        ),
        {"comment": "项目依赖数据源配置表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    connection_code: Mapped[str] = mapped_column(
        String(64), default="ck_local", nullable=False, comment="数据源连接编码"
    )
    source_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="数据源名称"
    )
    source_identifier: Mapped[str] = mapped_column(
        String(160), nullable=False, comment="外部数据源标识"
    )
    description: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="数据源表描述"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class ProjectDataDisplayConfig(Base):
    __tablename__ = "scm_project_data_display_config"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_scm_project_data_display_config_project"),
        {"comment": "项目数据概览展示配置表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    display_modules: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, comment="启用的数据概览展示模块"
    )
    positive_result_codes: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, comment="用于识别准确率统计的准确标注结果编码"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class ProjectCoverageCondition(Base):
    __tablename__ = "scm_project_coverage_condition"
    __table_args__ = (
        Index(
            "ix_scm_project_coverage_condition_project_sort",
            "project_id",
            "sort_order",
        ),
        {"comment": "项目数据概览覆盖样本条件表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    source_field_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="数据源字段名"
    )
    field_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="字段类型"
    )
    operator: Mapped[str] = mapped_column(String(32), nullable=False, comment="操作符")
    filter_value: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="筛选值"
    )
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


class ProjectDisplayField(Base):
    __tablename__ = "scm_project_display_field"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "source_field_name",
            name="uq_scm_project_display_field_project_field",
        ),
        Index("ix_scm_project_display_field_project_sort", "project_id", "sort_order"),
        Index("ix_scm_project_display_field_data_source", "data_source_id"),
        {"comment": "项目任务列表展示字段配置表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    data_source_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project_data_source.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联数据源配置ID",
    )
    source_field_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="外部数据源字段名"
    )
    field_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="字段类型"
    )
    display_alias: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="任务列表展示别名"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class AnnotationItem(Base):
    __tablename__ = "scm_project_annotation_item"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "source_field_name",
            name="uq_scm_project_annotation_item_project_field",
        ),
        Index(
            "ix_scm_project_annotation_item_project_sort", "project_id", "sort_order"
        ),
        Index("ix_scm_project_annotation_item_data_source", "data_source_id"),
        {"comment": "项目标注项字段配置表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    data_source_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project_data_source.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联数据源配置ID",
    )
    source_field_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="外部数据源字段名"
    )
    field_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="字段类型"
    )
    item_alias: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="标注弹窗展示名称"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class AnnotationResultOption(Base):
    __tablename__ = "scm_project_annotation_result_option"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "result_code",
            name="uq_scm_project_annotation_result_option_project_code",
        ),
        UniqueConstraint(
            "project_id",
            "result_name",
            name="uq_scm_project_annotation_result_option_project_name",
        ),
        Index(
            "ix_scm_project_annotation_result_option_project_sort",
            "project_id",
            "sort_order",
        ),
        {"comment": "项目标注结果选项配置表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    result_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="标注结果名称"
    )
    result_code: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="标注结果编码"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class DataSourceFieldSnapshot(Base):
    __tablename__ = "scm_project_data_source_field_snapshot"
    __table_args__ = (
        UniqueConstraint(
            "data_source_id",
            "source_field_name",
            name="uq_scm_project_data_source_field_snapshot_field",
        ),
        Index(
            "ix_scm_project_data_source_field_snapshot_project_sort",
            "project_id",
            "data_source_id",
            "sort_order",
        ),
        {"comment": "项目依赖数据源字段元信息快照表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    data_source_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project_data_source.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联数据源配置ID",
    )
    source_field_name: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="外部数据源字段名"
    )
    field_type: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="字段类型"
    )
    default_label: Mapped[str] = mapped_column(
        String(120), nullable=False, comment="字段默认展示别名"
    )
    source_comment: Mapped[str] = mapped_column(
        String(500), default="", nullable=False, comment="外部字段原始描述"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="外部字段顺序"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class SceneCategoryPrimary(Base):
    __tablename__ = "scm_scene_category_primary"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "active_category_name",
            name="uq_scm_scene_category_primary_project_name",
        ),
        UniqueConstraint(
            "category_code",
            name="uq_scm_scene_category_primary_category_code",
        ),
        Index("ix_scm_scene_category_primary_project_sort", "project_id", "sort_order"),
        Index(
            "ix_scm_scene_category_primary_project_created", "project_id", "created_at"
        ),
        {"comment": "场景分类树一级分类表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("scm_project.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联项目ID",
    )
    category_code: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="一级分类业务编号"
    )
    category_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="一级分类名称"
    )
    active_category_name: Mapped[str | None] = mapped_column(
        String(80),
        Computed(
            "case when `is_deleted` = 0 then `category_name` else null end",
            persisted=True,
        ),
        nullable=True,
        comment="未删除一级分类名称，用于同项目唯一约束",
    )
    category_definition: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="一级分类定义"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="更新人外部用户唯一标识",
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="更新人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class SceneCategorySecondary(Base):
    __tablename__ = "scm_scene_category_secondary"
    __table_args__ = (
        UniqueConstraint(
            "primary_category_id",
            "active_category_name",
            name="uq_scm_scene_category_secondary_parent_name",
        ),
        UniqueConstraint(
            "category_code",
            name="uq_scm_scene_category_secondary_category_code",
        ),
        Index(
            "ix_scm_scene_category_secondary_parent_sort",
            "primary_category_id",
            "sort_order",
        ),
        Index(
            "ix_scm_scene_category_secondary_parent_created",
            "primary_category_id",
            "created_at",
        ),
        {"comment": "场景分类树二级分类表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    primary_category_id: Mapped[int] = mapped_column(
        ForeignKey("scm_scene_category_primary.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联一级分类ID",
    )
    category_code: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="二级分类业务编号"
    )
    category_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="二级分类名称"
    )
    active_category_name: Mapped[str | None] = mapped_column(
        String(80),
        Computed(
            "case when `is_deleted` = 0 then `category_name` else null end",
            persisted=True,
        ),
        nullable=True,
        comment="未删除二级分类名称，用于同一级分类唯一约束",
    )
    category_definition: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="二级分类定义"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="更新人外部用户唯一标识",
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="更新人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class SceneCategoryTertiary(Base):
    __tablename__ = "scm_scene_category_tertiary"
    __table_args__ = (
        UniqueConstraint(
            "secondary_category_id",
            "active_category_name",
            name="uq_scm_scene_category_tertiary_parent_name",
        ),
        UniqueConstraint(
            "category_code",
            name="uq_scm_scene_category_tertiary_category_code",
        ),
        Index(
            "ix_scm_scene_category_tertiary_parent_sort",
            "secondary_category_id",
            "sort_order",
        ),
        Index("ix_scm_scene_category_tertiary_area", "area"),
        Index("ix_scm_scene_category_tertiary_status_updated", "status", "updated_at"),
        Index("ix_scm_scene_category_tertiary_created", "created_at"),
        {"comment": "场景分类树三级分类表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    secondary_category_id: Mapped[int] = mapped_column(
        ForeignKey("scm_scene_category_secondary.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联二级分类ID",
    )
    category_code: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="三级分类业务编号"
    )
    category_name: Mapped[str] = mapped_column(
        String(80), nullable=False, comment="三级分类名称"
    )
    active_category_name: Mapped[str | None] = mapped_column(
        String(80),
        Computed(
            "case when `is_deleted` = 0 then `category_name` else null end",
            persisted=True,
        ),
        nullable=True,
        comment="未删除三级分类名称，用于同二级分类唯一约束",
    )
    category_definition: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="三级分类定义"
    )
    keywords_text: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="关键词，按分号分隔"
    )
    area: Mapped[str] = mapped_column(String(32), nullable=False, comment="作用区域")
    status: Mapped[str] = mapped_column(
        String(32),
        default="draft",
        nullable=False,
        comment="场景信息状态：draft=草稿，official=正式",
    )
    remark: Mapped[str] = mapped_column(
        Text, default="", nullable=False, comment="备注"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False, comment="排序号"
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="软删除标识"
    )
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
    updated_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="更新人外部用户唯一标识",
    )
    updated_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="更新人"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False, comment="更新时间"
    )


class SceneCategoryImage(Base):
    __tablename__ = "scm_scene_category_image"
    __table_args__ = (
        UniqueConstraint(
            "tertiary_category_id",
            "file_asset_id",
            name="uq_scm_scene_category_image_category_file",
        ),
        Index(
            "ix_scm_scene_category_image_category_sort",
            "tertiary_category_id",
            "sort_order",
        ),
        Index("ix_scm_scene_category_image_file_asset", "file_asset_id"),
        {"comment": "场景三级分类图片绑定表"},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键ID"
    )
    tertiary_category_id: Mapped[int] = mapped_column(
        ForeignKey("scm_scene_category_tertiary.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联三级分类ID",
    )
    file_asset_id: Mapped[int] = mapped_column(
        ForeignKey("scm_file_asset.id", ondelete="CASCADE"),
        nullable=False,
        comment="关联文件资产ID",
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, comment="展示顺序")
    created_by_id: Mapped[str] = mapped_column(
        String(128),
        default="",
        nullable=False,
        comment="创建人外部用户唯一标识",
    )
    created_by: Mapped[str] = mapped_column(
        String(80), default="system", nullable=False, comment="创建人"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, comment="创建时间"
    )
