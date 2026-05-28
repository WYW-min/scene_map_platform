import type { StandardRuleItemPayload } from '../../api/standardRules'

export type RuleItemFieldKind =
  | 'text'
  | 'numeric'
  | 'datetime'
  | 'boolean'
  | 'string'
  | 'decimal'
  | 'date'
  | 'bool'
  | string

export type RuleItemContractField = {
  source_field_name: string
  field_kind: RuleItemFieldKind
  operators: string[]
}

type ValidateRuleItemContractParams = {
  item: StandardRuleItemPayload
  index: number
  total: number
  field?: RuleItemContractField
}

const NUMERIC_PATTERN = /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?$/
const DATETIME_PATTERN = /^(\d{4})-(\d{2})-(\d{2})(?: (\d{2}):(\d{2}):(\d{2}))?$/

export function isEmptyOperatorValue(operator?: string) {
  return isUnaryOperatorValue(operator)
}

export function isUnaryOperatorValue(operator?: string) {
  const clean = cleanText(operator)
  return clean === '为空' || clean === '不为空'
}

export function isExactlyEmptyOperatorValue(operator?: string) {
  return cleanText(operator) === '为空'
}

export function isBetweenOperatorValue(operator?: string) {
  const clean = cleanText(operator)
  return clean === '介于' || clean === '不介于'
}

export function normalizeBooleanOperand(value: unknown) {
  const clean = cleanText(value).toLowerCase()
  if (clean === 'true' || clean === '1' || clean === '是') return 'true'
  if (clean === 'false' || clean === '0' || clean === '否') return 'false'
  return ''
}

export function normalizeRuleItemFieldKind(kind: RuleItemFieldKind | undefined): 'text' | 'numeric' | 'datetime' | 'boolean' {
  const clean = cleanText(kind).toLowerCase()
  if (clean === 'string' || clean === 'text') return 'text'
  if (clean === 'decimal' || clean === 'numeric' || clean === 'number') return 'numeric'
  if (clean === 'date' || clean === 'datetime') return 'datetime'
  if (clean === 'bool' || clean === 'boolean') return 'boolean'
  return 'text'
}

export function validateRuleItemContract({ item, index, total, field }: ValidateRuleItemContractParams) {
  const prefix = `第 ${item.sort_order || index + 1} 条规则项：`
  const sourceFieldName = cleanText(item.source_field_name)
  if (!sourceFieldName) return `${prefix}请选择规则项字段`
  if (!field) return `${prefix}规则项字段不属于当前项目依赖数据源`

  const operator = cleanText(item.operator)
  if (!operator) return `${prefix}请选择操作符`
  if (!field.operators.includes(operator)) return `${prefix}操作符与字段类型不匹配`

  const value = cleanText(item.compare_value)
  const valueEnd = cleanText(item.compare_value_end)
  if (isUnaryOperatorValue(operator)) {
    if (value || valueEnd) return `${prefix}${operator}操作符不允许填写比较值`
    return validateRelation(item, index, total, prefix)
  }
  if (!isBetweenOperatorValue(operator) && valueEnd) return `${prefix}非区间类操作符不允许填写结束值`

  const kind = normalizeRuleItemFieldKind(field.field_kind)
  if (kind === 'numeric') {
    const error = validateNumericOperand(value, valueEnd, operator, prefix)
    if (error) return error
  } else if (kind === 'datetime') {
    const error = validateDatetimeOperand(value, valueEnd, operator, prefix)
    if (error) return error
  } else if (kind === 'boolean') {
    const error = validateBooleanOperand(value, valueEnd, prefix)
    if (error) return error
  } else {
    const error = validateTextOperand(value, valueEnd, prefix)
    if (error) return error
  }

  return validateRelation(item, index, total, prefix)
}

function validateTextOperand(value: string, valueEnd: string, prefix: string) {
  if (!value) return `${prefix}比较值不能为空`
  if (valueEnd) return `${prefix}非区间类操作符不允许填写结束值`
  return ''
}

function validateNumericOperand(value: string, valueEnd: string, operator: string, prefix: string) {
  if (isBetweenOperatorValue(operator)) {
    if (!value || !valueEnd) return `${prefix}介于类操作符必须填写起止比较值`
    const left = parseFiniteNumber(value)
    const right = parseFiniteNumber(valueEnd)
    if (left === null || right === null) return `${prefix}数字字段比较值必须为有限数字`
    if (left > right) return `${prefix}数值区间下限不能大于上限`
    return ''
  }
  if (!value) return `${prefix}比较值不能为空`
  if (parseFiniteNumber(value) === null) return `${prefix}数字字段比较值必须为有限数字`
  return ''
}

function validateDatetimeOperand(value: string, valueEnd: string, operator: string, prefix: string) {
  if (isBetweenOperatorValue(operator)) {
    if (!value || !valueEnd) return `${prefix}介于类操作符必须填写起止比较值`
    const start = parseDateTimeOperand(value)
    const end = parseDateTimeOperand(valueEnd)
    if (start === null || end === null) return `${prefix}日期时间字段比较值格式不正确`
    if (start > end) return `${prefix}日期时间区间开始时间不能晚于结束时间`
    return ''
  }
  if (!value) return `${prefix}比较值不能为空`
  if (parseDateTimeOperand(value) === null) return `${prefix}日期时间字段比较值格式不正确`
  return ''
}

function validateBooleanOperand(value: string, valueEnd: string, prefix: string) {
  if (valueEnd) return `${prefix}非区间类操作符不允许填写结束值`
  if (!value) return `${prefix}比较值不能为空`
  if (!normalizeBooleanOperand(value)) return `${prefix}布尔字段只能选择 是 或 否`
  return ''
}

function validateRelation(item: StandardRuleItemPayload, index: number, total: number, prefix: string) {
  if (index < total - 1 && !cleanText(item.logic_relation)) {
    return `${prefix}请选择与下一条规则项的连接关系`
  }
  return ''
}

function parseFiniteNumber(value: string) {
  if (!NUMERIC_PATTERN.test(value)) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function parseDateTimeOperand(value: string) {
  const match = DATETIME_PATTERN.exec(value)
  if (!match) return null
  const [, yearText, monthText, dayText, hourText = '0', minuteText = '0', secondText = '0'] = match
  const year = Number(yearText)
  const month = Number(monthText)
  const day = Number(dayText)
  const hour = Number(hourText)
  const minute = Number(minuteText)
  const second = Number(secondText)
  const parsed = new Date(year, month - 1, day, hour, minute, second)
  if (
    parsed.getFullYear() !== year ||
    parsed.getMonth() !== month - 1 ||
    parsed.getDate() !== day ||
    parsed.getHours() !== hour ||
    parsed.getMinutes() !== minute ||
    parsed.getSeconds() !== second
  ) {
    return null
  }
  return parsed.getTime()
}

function cleanText(value: unknown) {
  return String(value ?? '').trim()
}
