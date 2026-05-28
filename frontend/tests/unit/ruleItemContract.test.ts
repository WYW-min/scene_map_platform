import { describe, expect, it } from 'vitest'
import type { StandardRuleItemPayload } from '../../src/api/standardRules'
import {
  isBetweenOperatorValue,
  isEmptyOperatorValue,
  normalizeBooleanOperand,
  normalizeRuleItemFieldKind,
  isExactlyEmptyOperatorValue,
  validateRuleItemContract,
  type RuleItemContractField,
} from '../../src/pages/standard-rules/ruleItemContract'

function makeItem(overrides: Partial<StandardRuleItemPayload> = {}): StandardRuleItemPayload {
  return {
    source_field_name: 'print_content',
    field_type: 'string',
    field_label: '打印内容',
    operator: '包含',
    compare_value: '物流',
    compare_value_end: '',
    weight: 100,
    logic_relation: '',
    remark: '',
    sort_order: 1,
    ...overrides,
  }
}

const textField: RuleItemContractField = {
  source_field_name: 'print_content',
  field_kind: 'text',
  operators: ['包含', '不包含', '等于', '不等于', '为空', '不为空'],
}

const numericField: RuleItemContractField = {
  source_field_name: 'print_count',
  field_kind: 'numeric',
  operators: ['等于', '不等于', '大于', '大于等于', '小于', '小于等于', '介于', '不介于', '为空', '不为空'],
}

const datetimeField: RuleItemContractField = {
  source_field_name: 'created_at',
  field_kind: 'datetime',
  operators: ['等于', '不等于', '大于', '大于等于', '小于', '小于等于', '介于', '不介于', '为空', '不为空'],
}

const booleanField: RuleItemContractField = {
  source_field_name: 'is_active',
  field_kind: 'boolean',
  operators: ['等于', '不等于', '为空', '不为空'],
}

type ContractCase = {
  name: string
  field?: RuleItemContractField
  item: Partial<StandardRuleItemPayload>
  index?: number
  total?: number
  expected: string
}

const contractCases: ContractCase[] = [
  {
    name: '字段为空时提示选择规则项字段',
    field: textField,
    item: { source_field_name: '' },
    expected: '第 1 条规则项：请选择规则项字段',
  },
  {
    name: '字段不属于候选字段时提示数据源字段错误',
    field: undefined,
    item: { source_field_name: 'unknown_field' },
    expected: '第 1 条规则项：规则项字段不属于当前项目依赖数据源',
  },
  {
    name: '操作符为空时提示选择操作符',
    field: textField,
    item: { operator: '' },
    expected: '第 1 条规则项：请选择操作符',
  },
  {
    name: '操作符与字段类型不匹配时拒绝',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '包含', compare_value: '物流' },
    expected: '第 1 条规则项：操作符与字段类型不匹配',
  },
  {
    name: 'trim 后的操作符和操作数按有效值处理',
    field: textField,
    item: { operator: ' 包含 ', compare_value: ' 物流 ' },
    expected: '',
  },
  {
    name: '非最后一条规则项必须配置连接关系',
    field: textField,
    item: { sort_order: 2, logic_relation: '' },
    index: 1,
    total: 3,
    expected: '第 2 条规则项：请选择与下一条规则项的连接关系',
  },
  {
    name: '非最后一条规则项配置且关系后通过',
    field: textField,
    item: { logic_relation: 'and' },
    total: 2,
    expected: '',
  },
  {
    name: '文本包含允许非空操作数',
    field: textField,
    item: { operator: '包含', compare_value: '物流' },
    expected: '',
  },
  {
    name: '文本不包含允许非空操作数',
    field: textField,
    item: { operator: '不包含', compare_value: '售后' },
    expected: '',
  },
  {
    name: '文本等于允许 false 字符串作为非空值',
    field: textField,
    item: { operator: '等于', compare_value: 'false' },
    expected: '',
  },
  {
    name: '文本不等于允许 0 字符串作为非空值',
    field: textField,
    item: { operator: '不等于', compare_value: '0' },
    expected: '',
  },
  {
    name: '文本操作数为空时拒绝',
    field: textField,
    item: { operator: '包含', compare_value: '   ' },
    expected: '第 1 条规则项：比较值不能为空',
  },
  {
    name: '文本为空操作符不允许填写操作数',
    field: textField,
    item: { operator: '为空', compare_value: '物流' },
    expected: '第 1 条规则项：为空操作符不允许填写比较值',
  },
  {
    name: '文本为空操作符不填写操作数时通过',
    field: textField,
    item: { operator: '为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '文本不为空操作符不填写操作数时通过',
    field: textField,
    item: { operator: '不为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '文本不为空操作符不允许填写操作数',
    field: textField,
    item: { operator: '不为空', compare_value: '物流' },
    expected: '第 1 条规则项：不为空操作符不允许填写比较值',
  },
  {
    name: '文本字段不允许填写结束值',
    field: textField,
    item: { operator: '包含', compare_value: '物流', compare_value_end: '订单' },
    expected: '第 1 条规则项：非区间类操作符不允许填写结束值',
  },
  {
    name: '数值等于允许精确数字',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '等于', compare_value: '12' },
    expected: '',
  },
  {
    name: '数值不等于允许精确数字',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '不等于', compare_value: '12' },
    expected: '',
  },
  {
    name: '数值为空不填写操作数时通过',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '数值不为空不填写操作数时通过',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '不为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '数值大于允许 0',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: '0' },
    expected: '',
  },
  {
    name: '数值大于等于允许负数',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于等于', compare_value: '-3' },
    expected: '',
  },
  {
    name: '数值小于允许小数',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '小于', compare_value: '0.25' },
    expected: '',
  },
  {
    name: '数值小于等于允许科学计数法',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '小于等于', compare_value: '1e3' },
    expected: '',
  },
  {
    name: '数值非区间操作符不允许结束值',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: '1', compare_value_end: '9' },
    expected: '第 1 条规则项：非区间类操作符不允许填写结束值',
  },
  {
    name: '数值介于允许闭区间端点相等',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '介于', compare_value: '5', compare_value_end: '5' },
    expected: '',
  },
  {
    name: '数值不介于允许下限小于上限',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '不介于', compare_value: '-1.5', compare_value_end: '9.25' },
    expected: '',
  },
  {
    name: '数值区间缺少结束值时拒绝',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '介于', compare_value: '1', compare_value_end: '' },
    expected: '第 1 条规则项：介于类操作符必须填写起止比较值',
  },
  {
    name: '数值区间下限大于上限时拒绝',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '介于', compare_value: '10', compare_value_end: '1' },
    expected: '第 1 条规则项：数值区间下限不能大于上限',
  },
  {
    name: '数值拒绝 NaN',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: 'NaN' },
    expected: '第 1 条规则项：数字字段比较值必须为有限数字',
  },
  {
    name: '数值拒绝 Infinity',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: 'Infinity' },
    expected: '第 1 条规则项：数字字段比较值必须为有限数字',
  },
  {
    name: '数值拒绝千分位逗号',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: '1,000' },
    expected: '第 1 条规则项：数字字段比较值必须为有限数字',
  },
  {
    name: '数值拒绝中文',
    field: numericField,
    item: { source_field_name: 'print_count', operator: '大于', compare_value: '中文' },
    expected: '第 1 条规则项：数字字段比较值必须为有限数字',
  },
  {
    name: '日期允许 YYYY-MM-DD 区间',
    field: datetimeField,
    item: {
      source_field_name: 'created_at',
      operator: '介于',
      compare_value: '2026-05-01',
      compare_value_end: '2026-05-02',
    },
    expected: '',
  },
  {
    name: '日期时间允许 YYYY-MM-DD HH:mm:ss 区间',
    field: datetimeField,
    item: {
      source_field_name: 'created_at',
      operator: '介于',
      compare_value: '2026-05-01 00:00:00',
      compare_value_end: '2026-05-02 23:59:59',
    },
    expected: '',
  },
  {
    name: '日期时间拒绝斜杠格式',
    field: datetimeField,
    item: {
      source_field_name: 'created_at',
      operator: '介于',
      compare_value: '2026/05/01',
      compare_value_end: '2026/05/02',
    },
    expected: '第 1 条规则项：日期时间字段比较值格式不正确',
  },
  {
    name: '日期时间拒绝 T 分隔格式',
    field: datetimeField,
    item: {
      source_field_name: 'created_at',
      operator: '介于',
      compare_value: '2026-05-01T00:00:00',
      compare_value_end: '2026-05-02T00:00:00',
    },
    expected: '第 1 条规则项：日期时间字段比较值格式不正确',
  },
  {
    name: '日期时间开始晚于结束时拒绝',
    field: datetimeField,
    item: {
      source_field_name: 'created_at',
      operator: '介于',
      compare_value: '2026-05-03',
      compare_value_end: '2026-05-02',
    },
    expected: '第 1 条规则项：日期时间区间开始时间不能晚于结束时间',
  },
  {
    name: '日期时间等于允许 YYYY-MM-DD',
    field: datetimeField,
    item: { source_field_name: 'created_at', operator: '等于', compare_value: '2026-05-01' },
    expected: '',
  },
  {
    name: '日期时间大于允许 YYYY-MM-DD',
    field: datetimeField,
    item: { source_field_name: 'created_at', operator: '大于', compare_value: '2026-05-01' },
    expected: '',
  },
  {
    name: '日期时间为空不填写操作数时通过',
    field: datetimeField,
    item: { source_field_name: 'created_at', operator: '为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '日期时间不为空不填写操作数时通过',
    field: datetimeField,
    item: { source_field_name: 'created_at', operator: '不为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '布尔等于允许 true',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: 'true' },
    expected: '',
  },
  {
    name: '布尔等于允许 false 且不当作空值',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: 'false' },
    expected: '',
  },
  {
    name: '布尔不等于允许 1',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '不等于', compare_value: '1' },
    expected: '',
  },
  {
    name: '布尔不等于允许 0 且不当作空值',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '不等于', compare_value: '0' },
    expected: '',
  },
  {
    name: '布尔等于允许是',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: '是' },
    expected: '',
  },
  {
    name: '布尔等于允许否且不当作空值',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: '否' },
    expected: '',
  },
  {
    name: '布尔操作数为空时拒绝',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: '' },
    expected: '第 1 条规则项：比较值不能为空',
  },
  {
    name: '布尔非法值时拒绝',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: '可能' },
    expected: '第 1 条规则项：布尔字段只能选择 是 或 否',
  },
  {
    name: '布尔为空不填写操作数时通过',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '布尔不为空不填写操作数时通过',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '不为空', compare_value: '', compare_value_end: '' },
    expected: '',
  },
  {
    name: '布尔为空不允许填写操作数',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '为空', compare_value: '是' },
    expected: '第 1 条规则项：为空操作符不允许填写比较值',
  },
  {
    name: '布尔字段不允许结束值',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '等于', compare_value: 'true', compare_value_end: 'false' },
    expected: '第 1 条规则项：非区间类操作符不允许填写结束值',
  },
  {
    name: '布尔字段不支持包含',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '包含', compare_value: 'true' },
    expected: '第 1 条规则项：操作符与字段类型不匹配',
  },
  {
    name: '布尔字段不支持介于',
    field: booleanField,
    item: { source_field_name: 'is_active', operator: '介于', compare_value: '0', compare_value_end: '1' },
    expected: '第 1 条规则项：操作符与字段类型不匹配',
  },
]

describe('rule item contract matrix', () => {
  it.each(contractCases)('$name', ({ field, item, index = 0, total = 1, expected }) => {
    expect(
      validateRuleItemContract({
        item: makeItem(item),
        index,
        total,
        field,
      }),
    ).toBe(expected)
  })
})

describe('rule item contract helpers', () => {
  it('normalizes supported boolean operands', () => {
    expect(normalizeBooleanOperand('true')).toBe('true')
    expect(normalizeBooleanOperand('1')).toBe('true')
    expect(normalizeBooleanOperand('是')).toBe('true')
    expect(normalizeBooleanOperand('false')).toBe('false')
    expect(normalizeBooleanOperand('0')).toBe('false')
    expect(normalizeBooleanOperand('否')).toBe('false')
    expect(normalizeBooleanOperand('可能')).toBe('')
  })

  it('accepts sample-condition field kind names for rule items', () => {
    expect(normalizeRuleItemFieldKind('string')).toBe('text')
    expect(normalizeRuleItemFieldKind('decimal')).toBe('numeric')
    expect(normalizeRuleItemFieldKind('date')).toBe('datetime')
    expect(normalizeRuleItemFieldKind('bool')).toBe('boolean')

    expect(
      validateRuleItemContract({
        item: makeItem({
          source_field_name: 'print_count',
          operator: '等于',
          compare_value: '12',
        }),
        index: 0,
        total: 1,
        field: {
          source_field_name: 'print_count',
          field_kind: 'decimal',
          operators: numericField.operators,
        },
      }),
    ).toBe('')
  })

  it('detects empty and between operators after trim', () => {
    expect(isEmptyOperatorValue(' 为空 ')).toBe(true)
    expect(isEmptyOperatorValue(' 不为空 ')).toBe(true)
    expect(isEmptyOperatorValue('等于')).toBe(false)
    expect(isExactlyEmptyOperatorValue(' 不为空 ')).toBe(false)
    expect(isBetweenOperatorValue(' 介于 ')).toBe(true)
    expect(isBetweenOperatorValue('不介于')).toBe(true)
    expect(isBetweenOperatorValue('大于')).toBe(false)
  })
})
