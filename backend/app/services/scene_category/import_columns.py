from __future__ import annotations

from app.services.imports import ImportColumn


IMPORT_COLUMNS = [
    ImportColumn(
        header="一级分类名称",
        field="level_1_name",
        width=18,
        example="交易服务",
        description="必填；已存在时复用，不覆盖已有定义。",
    ),
    ImportColumn(
        header="一级分类定义",
        field="level_1_definition",
        width=28,
        example="交易链路相关场景",
        description="必填；一级分类不存在时写入；已存在且定义不同会提示警告，不覆盖。",
    ),
    ImportColumn(
        header="二级分类名称",
        field="level_2_name",
        width=18,
        example="订单咨询",
        description="必填；同一一级分类下已存在时复用，不覆盖已有定义。",
    ),
    ImportColumn(
        header="二级分类定义",
        field="level_2_definition",
        width=28,
        example="订单履约咨询",
        description="必填；二级分类不存在时写入；已存在且定义不同会提示警告，不覆盖。",
    ),
    ImportColumn(
        header="三级分类名称",
        field="level_3_name",
        width=18,
        example="发票开具",
        description="必填；同一二级分类下已存在时校验失败，不覆盖。",
    ),
    ImportColumn(
        header="三级分类定义",
        field="level_3_definition",
        width=36,
        example="识别用户咨询发票抬头和开票状态的表达",
        description="必填；三级分类的业务定义。",
    ),
    ImportColumn(
        header="关键词",
        field="keywords",
        width=22,
        example="发票;开票",
        description="必填；多个关键词使用分号或逗号分隔。",
    ),
    ImportColumn(
        header="作用区域",
        field="area",
        width=14,
        example="中国大陆",
        description="必填；可选：中国大陆、中国非大陆、海外。",
    ),
    ImportColumn(
        header="备注",
        field="remark",
        width=30,
        example="示例行，导入前请删除或替换",
        description="场景分类备注。",
    ),
]

IMPORT_TEMPLATE_HEADERS = [item.header for item in IMPORT_COLUMNS]
IMPORT_FIELD_BY_HEADER = {item.header: item.field for item in IMPORT_COLUMNS}
IMPORT_HEADER_BY_FIELD = {
    "project_id": "当前项目",
    **{item.field: item.header for item in IMPORT_COLUMNS},
}
IMPORT_REQUIRED_HEADERS = [
    "一级分类名称",
    "一级分类定义",
    "二级分类名称",
    "二级分类定义",
    "三级分类名称",
    "三级分类定义",
    "关键词",
    "作用区域",
]
IMPORT_ADDITIONAL_NOTES = [
    ("当前项目", "无需在模板中填写；导入时默认写入页面当前项目。"),
    ("一级/二级分类", "已存在时复用，不覆盖已有定义；不存在时新增并写入定义。"),
    ("三级分类名称", "必填；同一二级分类下已存在时校验失败，不覆盖。"),
    ("关键词", "必填；多个关键词使用分号或逗号分隔。"),
    ("作用区域", "必填；可选：中国大陆、中国非大陆、海外。"),
]
