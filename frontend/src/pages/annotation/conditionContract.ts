import type { AnnotationConditionPayload } from '../../api/annotation'
import type { AnnotationFieldOption } from './types'

export type AnnotationFieldKind = 'string' | 'decimal' | 'bool' | 'date'

export const FIELD_KIND_LABELS: Record<AnnotationFieldKind, string> = {
  string: 'string',
  decimal: 'decimal',
  bool: 'bool',
  date: 'date',
}

const STRING_OPERATORS = ['包含', '不包含', '等于', '不等于', '为空', '不为空']
const COMPARABLE_OPERATORS = [
  '等于',
  '不等于',
  '大于',
  '大于等于',
  '小于',
  '小于等于',
  '介于',
  '不介于',
  '为空',
  '不为空',
]
const DECIMAL_OPERATORS = COMPARABLE_OPERATORS
const DATE_OPERATORS = COMPARABLE_OPERATORS
const BOOL_OPERATORS = ['等于', '不等于', '为空', '不为空']
const NUMERIC_PATTERN = /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/
const DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/

export function normalizeAnnotationFieldKind(fieldType: string): AnnotationFieldKind {
  const clean = unwrapType(String(fieldType || '').trim().toLowerCase())
  if (clean === 'bool' || clean === 'boolean') return 'bool'
  if (clean.includes('date') || clean.includes('time')) return 'date'
  if (
    clean === 'decimal' ||
    clean === 'integer' ||
    clean === 'bigint' ||
    clean === 'smallint' ||
    clean === 'tinyint' ||
    clean === 'double' ||
    clean === 'numeric' ||
    clean === 'number' ||
    clean.startsWith('decimal') ||
    clean.startsWith('int') ||
    clean.startsWith('uint') ||
    clean.startsWith('float')
  ) {
    return 'decimal'
  }
  return 'string'
}

export function operatorsForFieldKind(kind: AnnotationFieldKind) {
  if (kind === 'decimal') return DECIMAL_OPERATORS
  if (kind === 'date') return DATE_OPERATORS
  if (kind === 'bool') return BOOL_OPERATORS
  return STRING_OPERATORS
}

export function isBetweenOperator(operator?: string) {
  return operator === '介于' || operator === '不介于'
}

export function isEmptyOperator(operator?: string) {
  return isUnaryOperator(operator)
}

export function isUnaryOperator(operator?: string) {
  return operator === '为空'
    || operator === '不为空'
}

export function hasConditionInput(condition: AnnotationConditionPayload) {
  return Boolean(
    cleanText(condition.source_field_name) ||
      cleanText(condition.operator) ||
      cleanText(condition.filter_value) ||
      cleanText(condition.filter_value_end),
  )
}

export function validateAnnotationCondition(
  condition: AnnotationConditionPayload,
  index: number,
  field?: AnnotationFieldOption,
) {
  const prefix = `第 ${index + 1} 条筛选条件：`
  if (!cleanText(condition.source_field_name)) return `${prefix}请选择字段`
  if (!field) return `${prefix}字段不属于当前项目展示字段`
  const operator = cleanText(condition.operator)
  if (!operator) return `${prefix}请选择操作符`
  const kind = normalizeAnnotationFieldKind(field.field_type)
  if (!operatorsForFieldKind(kind).includes(operator)) return `${prefix}操作符与字段类型不匹配`

  const value = cleanText(condition.filter_value)
  const valueEnd = cleanText(condition.filter_value_end)
  if (isUnaryOperator(operator)) {
    if (value || valueEnd) return `${prefix}${operator}操作符不允许填写筛选值`
    return ''
  }
  if (!isBetweenOperator(operator) && valueEnd) return `${prefix}非区间类操作符不允许填写结束值`
  if (kind === 'decimal') return validateDecimalValue(value, valueEnd, operator, prefix)
  if (kind === 'date') return validateDateValue(value, valueEnd, operator, prefix)
  if (kind === 'bool') return validateBoolValue(value, valueEnd, prefix)
  return validateStringValue(value, valueEnd, prefix)
}

export function fieldTooltipText(field: AnnotationFieldOption) {
  if (field.label && field.label !== field.source_field_name) {
    return `${field.label}（${field.source_field_name}，${FIELD_KIND_LABELS[normalizeAnnotationFieldKind(field.field_type)]}）`
  }
  return `${field.source_field_name}（${FIELD_KIND_LABELS[normalizeAnnotationFieldKind(field.field_type)]}）`
}

function validateStringValue(value: string, valueEnd: string, prefix: string) {
  if (!value) return `${prefix}筛选值不能为空`
  if (valueEnd) return `${prefix}非区间类操作符不允许填写结束值`
  return ''
}

function validateDecimalValue(value: string, valueEnd: string, operator: string, prefix: string) {
  if (isBetweenOperator(operator)) {
    if (!value || !valueEnd) return `${prefix}介于类操作符必须填写起止筛选值`
    const left = parseFiniteNumber(value)
    const right = parseFiniteNumber(valueEnd)
    if (left === null || right === null) return `${prefix}数字字段筛选值必须为有限数字`
    if (left > right) return `${prefix}数值区间下限不能大于上限`
    return ''
  }
  if (!value) return `${prefix}筛选值不能为空`
  if (parseFiniteNumber(value) === null) return `${prefix}数字字段筛选值必须为有限数字`
  return ''
}

function validateDateValue(value: string, valueEnd: string, operator: string, prefix: string) {
  if (isBetweenOperator(operator)) {
    if (!value || !valueEnd) return `${prefix}介于类操作符必须填写起止筛选值`
    const start = parseDateOperand(value)
    const end = parseDateOperand(valueEnd)
    if (start === null || end === null) return `${prefix}日期字段筛选值格式必须为 YYYY-MM-DD`
    if (start > end) return `${prefix}日期区间开始日期不能晚于结束日期`
    return ''
  }
  if (!value) return `${prefix}筛选值不能为空`
  if (parseDateOperand(value) === null) return `${prefix}日期字段筛选值格式必须为 YYYY-MM-DD`
  return ''
}

function validateBoolValue(value: string, valueEnd: string, prefix: string) {
  if (valueEnd) return `${prefix}非区间类操作符不允许填写结束值`
  if (!value) return `${prefix}筛选值不能为空`
  if (!['true', 'false'].includes(value)) return `${prefix}布尔字段只能选择 是 或 否`
  return ''
}

function parseFiniteNumber(value: string) {
  if (!NUMERIC_PATTERN.test(value)) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function parseDateOperand(value: string) {
  const match = DATE_PATTERN.exec(value)
  if (!match) return null
  const [, yearText, monthText, dayText] = match
  const year = Number(yearText)
  const month = Number(monthText)
  const day = Number(dayText)
  const parsed = new Date(year, month - 1, day)
  if (
    parsed.getFullYear() !== year ||
    parsed.getMonth() !== month - 1 ||
    parsed.getDate() !== day
  ) {
    return null
  }
  return parsed.getTime()
}

function unwrapType(value: string) {
  let clean = value
  let changed = true
  while (changed) {
    changed = false
    for (const wrapper of ['nullable', 'lowcardinality']) {
      const prefix = `${wrapper}(`
      if (clean.startsWith(prefix) && clean.endsWith(')')) {
        clean = clean.slice(prefix.length, -1).trim()
        changed = true
        break
      }
    }
  }
  return clean
}

function cleanText(value: unknown) {
  return String(value ?? '').trim()
}
