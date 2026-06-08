import type { SelectProps } from 'ant-design-vue'
import type { AnnotationConditionPayload } from '../../api/annotation'
import type { AnnotationFieldOption } from '../annotation/types'
import type { EditableDisplayField, EditableResultRow } from './types'
import { cleanFieldDisplayName, fieldInfoText } from '../../utils/fieldLabels'

export const DATA_DISPLAY_MODULE_OPTIONS = [
  { label: '总标注任务统计', value: 'overview_pie' },
  { label: '各批次标注完成度', value: 'batch_completion' },
  { label: '各批次识别准确率', value: 'batch_recognition_accuracy' },
  { label: '各批次标注项准确率', value: 'batch_annotation_item_accuracy' },
]

const POSITIVE_RESULT_HINTS = new Set(['通过', '合格', '正确', '命中', '是', '准确', '正样本'])

export function defaultDataDisplayModules() {
  return DATA_DISPLAY_MODULE_OPTIONS.map((item) => item.value)
}

export function makeEditableResultCode() {
  const random = globalThis.crypto?.randomUUID?.().replaceAll('-', '') ?? Math.random().toString(16).slice(2)
  return `result_${random}`
}

export function ensureResultCode(row: EditableResultRow) {
  if (!row.result_code) {
    row.result_code = makeEditableResultCode()
  }
  return row.result_code
}

export function inferPositiveResultCodes(rows: EditableResultRow[]) {
  const namedRows = rows.filter((item) => item.result_name.trim())
  const matched = namedRows
    .filter((item) => POSITIVE_RESULT_HINTS.has(item.result_name.trim()))
    .map((item) => ensureResultCode(item))
  if (matched.length) return matched
  return namedRows[0] ? [ensureResultCode(namedRows[0])] : []
}

export function toPositiveResultOptions(rows: EditableResultRow[]): SelectProps['options'] {
  return rows
    .filter((item) => item.result_name.trim())
    .map((item) => ({
      label: item.result_name.trim(),
      value: ensureResultCode(item),
    }))
}

export function toCoverageFieldOptions(rows: EditableDisplayField[]): AnnotationFieldOption[] {
  return rows
    .filter((item) => item.checked)
    .map((item) => {
      const label = cleanFieldDisplayName(item.display_alias, item.source_field_name)
      return {
        source_field_name: item.source_field_name,
        field_type: item.field_type,
        label,
        title: fieldInfoText(item.source_field_name, item.field_type, item.default_label),
      }
    })
}

export function normalizeCoverageConditions(
  conditions: AnnotationConditionPayload[],
  fields: AnnotationFieldOption[],
) {
  const fieldByName = new Map(fields.map((item) => [item.source_field_name, item]))
  const activeConditions = conditions.filter((item) => {
    return Boolean(
      item.source_field_name ||
        item.operator ||
        item.filter_value ||
        item.filter_value_end,
    )
  })
  return activeConditions.map((item, index) => {
    const field = fieldByName.get(item.source_field_name)
    return {
      ...item,
      field_type: field?.field_type ?? item.field_type,
      logic_relation: index < activeConditions.length - 1 ? item.logic_relation || 'and' : '',
      sort_order: index + 1,
    }
  })
}
