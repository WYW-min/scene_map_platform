from __future__ import annotations

from typing import Literal

from app.services.imports import ImportColumn

ColumnScope = Literal["rule", "item"]
RequiredMode = Literal["all", "anchor", "never"]


IMPORT_COLUMNS = [
    ImportColumn(
        header="所属标准规则名称",
        field="rule_name",
        scope="rule",
        required="all",
        width=26,
        example="物流进度识别规则",
        description="每行必填；导入时按所属标准规则名称分组，同一项目下不可与已有标准规则重复。",
    ),
    ImportColumn(
        header="所属规则类型",
        field="rule_type",
        scope="rule",
        required="anchor",
        width=16,
        example="确定性",
        description="所属标准规则的规则类型；只读取同一所属标准规则名称分组内规则项序号为1的行。可填：确定性、非确定性。",
    ),
    ImportColumn(
        header="所属规则一级分类",
        field="level_1_name",
        scope="rule",
        required="anchor",
        width=20,
        example="交易服务",
        description="所属标准规则的一级分类；只读取同一所属标准规则名称分组内规则项序号为1的行。",
    ),
    ImportColumn(
        header="所属规则二级分类",
        field="level_2_name",
        scope="rule",
        required="anchor",
        width=20,
        example="订单咨询",
        description="所属标准规则的二级分类；只读取同一所属标准规则名称分组内规则项序号为1的行。",
    ),
    ImportColumn(
        header="所属规则三级分类",
        field="level_3_name",
        scope="rule",
        required="anchor",
        width=20,
        example="物流进度查询",
        description="所属标准规则的三级分类；只读取同一所属标准规则名称分组内规则项序号为1的行，并必须匹配当前项目下唯一三级分类路径。",
    ),
    ImportColumn(
        header="规则项序号",
        field="item_order",
        scope="item",
        required="all",
        width=12,
        example=1,
        description="同一规则内从1开始且必须连续，不能重复。",
    ),
    ImportColumn(
        header="规则项字段",
        field="source_field_name",
        scope="item",
        required="all",
        width=18,
        example="print_content",
        description="必填；填写当前项目依赖数据源中的字段名。",
    ),
    ImportColumn(
        header="操作符",
        field="operator",
        scope="item",
        required="all",
        width=12,
        example="包含",
        description=(
            "文本：包含/不包含/等于/不等于/为空/不为空；数字、日期时间："
            "等于/不等于/大于/大于等于/小于/小于等于/介于/不介于/为空/不为空；"
            "布尔：等于/不等于/为空/不为空。"
        ),
    ),
    ImportColumn(
        header="比较值",
        field="compare_value",
        scope="item",
        required="never",
        width=24,
        example="物流",
        description="为空/不为空无需填写；文本空值按 NULL 或空字符串判断；介于类操作符可用“开始~结束”填写。",
    ),
    ImportColumn(
        header="权重",
        field="weight",
        scope="item",
        required="all",
        width=10,
        example=100,
        description="单项0到100；同一规则权重合计必须在80到100。",
    ),
    ImportColumn(
        header="规则项连接关系",
        field="logic_relation",
        scope="item",
        required="never",
        width=16,
        example="",
        description="同一所属标准规则名称分组内，除序号最大的规则项外必填：且/或；序号最大的规则项留空。",
    ),
    ImportColumn(
        header="所属规则备注",
        field="reference_text",
        scope="rule",
        required="never",
        width=30,
        example="标准规则级备注，只读取规则项序号为 1 的行",
        description="所属标准规则的备注；只读取同一所属标准规则名称分组内规则项序号为1的行，其他行备注会被忽略。",
    ),
]

IMPORT_TEMPLATE_HEADERS = [item.header for item in IMPORT_COLUMNS]
IMPORT_HEADER_BY_FIELD = {item.field: item.header for item in IMPORT_COLUMNS}
IMPORT_RULE_REQUIRED_HEADERS = [
    item.header
    for item in IMPORT_COLUMNS
    if item.scope == "rule" and item.required == "anchor"
]
IMPORT_ALL_ROW_REQUIRED_HEADERS = [
    item.header for item in IMPORT_COLUMNS if item.required == "all"
]
IMPORT_EXAMPLE_ROW = [item.example for item in IMPORT_COLUMNS]
IMPORT_COLUMN_WIDTHS = [item.width for item in IMPORT_COLUMNS]
IMPORT_ADDITIONAL_NOTES = [
    (
        "导入语义",
        "标准规则导入只新增规则，不编辑已有规则，也不会生成新版本；同一项目下所属标准规则名称不能与已有标准规则重复。",
    ),
    (
        "分组规则",
        "系统按“所属标准规则名称”分组；同一组内“规则项序号”必须从 1 开始连续递增，不能重复。",
    ),
    (
        "规则级字段",
        "所属规则类型、所属规则一级分类、所属规则二级分类、所属规则三级分类、所属规则备注只读取同一分组内规则项序号为 1 的行。",
    ),
    (
        "连接关系",
        "同一所属标准规则名称分组内，除序号最大的规则项外必须填写“且”或“或”；序号最大的规则项留空，若填写会被系统忽略并提示警告。",
    ),
]
