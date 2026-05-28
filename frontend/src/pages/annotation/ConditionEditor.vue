<script setup lang="ts">
import { computed, h } from 'vue'
import { ClearOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons-vue'
import type { AnnotationConditionPayload } from '../../api/annotation'
import {
  fieldTooltipText,
  isBetweenOperator,
  isUnaryOperator,
  normalizeAnnotationFieldKind,
  operatorsForFieldKind,
} from './conditionContract'
import type { AnnotationFieldOption } from './types'

type ConditionValidationStatus = 'pending' | 'valid' | 'invalid'

const props = withDefaults(defineProps<{
  conditions: AnnotationConditionPayload[]
  fields: AnnotationFieldOption[]
  showAddButton?: boolean
  emptyText?: string
  validationErrors?: Record<number, string>
  validationStatus?: ConditionValidationStatus
}>(), {
  showAddButton: true,
  emptyText: '未设置筛选条件！！！将从当前数据源中进行全量无放回随机抽样。',
  validationStatus: 'pending',
})

const emit = defineEmits<{
  'update:conditions': [value: AnnotationConditionPayload[]]
}>()

const fieldByName = computed(() => new Map(props.fields.map((item) => [item.source_field_name, item])))

function emptyCondition(sortOrder: number): AnnotationConditionPayload {
  return {
    source_field_name: '',
    field_type: 'string',
    operator: '',
    filter_value: '',
    filter_value_end: '',
    logic_relation: '',
    sort_order: sortOrder,
  }
}

function selectValue(value: string) {
  return value || undefined
}

function addCondition() {
  const existing = props.conditions.map((item, index) => ({
    ...item,
    logic_relation: index === props.conditions.length - 1 ? item.logic_relation || 'and' : item.logic_relation,
  }))
  emit('update:conditions', [...existing, emptyCondition(props.conditions.length + 1)])
}

defineExpose({ addCondition })

function updateCondition(index: number, patch: Partial<AnnotationConditionPayload>) {
  const next = props.conditions.map((item, itemIndex) => {
    if (itemIndex !== index) return item
    const field = patch.source_field_name ? fieldByName.value.get(patch.source_field_name) : undefined
    const sourceFieldChanged = patch.source_field_name !== undefined
    const operatorChanged = patch.operator !== undefined
    return {
      ...item,
      ...patch,
      field_type: field?.field_type ?? patch.field_type ?? item.field_type,
      operator: sourceFieldChanged ? '' : patch.operator ?? item.operator,
      filter_value: sourceFieldChanged || operatorChanged ? '' : patch.filter_value ?? item.filter_value,
      filter_value_end: sourceFieldChanged || operatorChanged ? '' : patch.filter_value_end ?? item.filter_value_end,
      sort_order: index + 1,
    }
  })
  emit('update:conditions', normalizeSort(next))
}

function operatorOptions(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  if (!field) return []
  return operatorsForFieldKind(normalizeAnnotationFieldKind(field.field_type))
}

function selectedFieldTitle(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  return field ? field.title || fieldTooltipText(field) : ''
}

function isDateCondition(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  return field ? normalizeAnnotationFieldKind(field.field_type) === 'date' : false
}

function isDecimalCondition(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  return field ? normalizeAnnotationFieldKind(field.field_type) === 'decimal' : false
}

function isBoolCondition(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  return field ? normalizeAnnotationFieldKind(field.field_type) === 'bool' : false
}

function emptyOperatorPlaceholder(condition: AnnotationConditionPayload) {
  const field = fieldByName.value.get(condition.source_field_name)
  const operator = condition.operator === '不为空' ? '不为空' : '为空'
  if (!field) return `${operator}无需填写筛选值`
  if (normalizeAnnotationFieldKind(field.field_type) !== 'string') {
    return operator === '不为空' ? '匹配非 NULL，无需填写筛选值' : '匹配 NULL，无需填写筛选值'
  }
  return operator === '不为空'
    ? '匹配非 NULL 且非空字符串，无需填写筛选值'
    : '匹配 NULL 或空字符串，无需填写筛选值'
}

function hasOperator(condition: AnnotationConditionPayload) {
  return Boolean(condition.operator)
}

function handleFieldChange(index: number, value: unknown) {
  updateCondition(index, { source_field_name: value === undefined || value === null ? '' : String(value) })
}

function handleOperatorChange(index: number, value: unknown) {
  updateCondition(index, { operator: value === undefined || value === null ? '' : String(value) })
}

function handleRelationChange(index: number, value: unknown) {
  updateCondition(index, { logic_relation: String(value) })
}

function handleBoolChange(index: number, value: unknown) {
  updateCondition(index, { filter_value: value === undefined || value === null ? '' : String(value) })
}

function handleNumberInputChange(
  index: number,
  key: 'filter_value' | 'filter_value_end',
  value: string | number | null,
) {
  updateCondition(index, { [key]: value === undefined || value === null ? '' : String(value) })
}

function numberInputValue(value: string) {
  if (value === undefined || value === null || String(value).trim() === '') return undefined
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : undefined
}

function dateRangeValue(condition: AnnotationConditionPayload): [string, string] | undefined {
  if (!condition.filter_value || !condition.filter_value_end) return undefined
  return [condition.filter_value, condition.filter_value_end]
}

function handleDateRangePickerChange(index: number, _dates: unknown, dateStrings: string[]) {
  updateCondition(index, {
    filter_value: dateStrings[0] ?? '',
    filter_value_end: dateStrings[1] ?? '',
  })
}

function handleTextInput(
  index: number,
  key: 'filter_value' | 'filter_value_end',
  event: Event,
) {
  updateCondition(index, { [key]: eventValue(event) })
}

function removeCondition(index: number) {
  emit('update:conditions', normalizeSort(props.conditions.filter((_, itemIndex) => itemIndex !== index)))
}

function clearCondition(index: number) {
  const next = props.conditions.map((item, itemIndex) => {
    if (itemIndex !== index) return item
    return {
      ...emptyCondition(index + 1),
      logic_relation: itemIndex < props.conditions.length - 1 ? item.logic_relation || 'and' : '',
    }
  })
  emit('update:conditions', normalizeSort(next))
}

function normalizeSort(values: AnnotationConditionPayload[]) {
  return values.map((item, index) => ({
    ...item,
    logic_relation: index < values.length - 1 ? item.logic_relation || 'and' : '',
    sort_order: index + 1,
  }))
}

function eventValue(event: Event) {
  return (event.target as HTMLInputElement).value
}

function validationError(index: number) {
  return props.validationErrors?.[index + 1] ?? ''
}

function displayValidationError(index: number) {
  return validationError(index).replace(/^第\s*\d+\s*条筛选条件：/, '')
}

function hasRowValidationFeedback() {
  return Object.keys(props.validationErrors ?? {}).length > 0
}

function isConditionRowValid(index: number) {
  if (props.validationStatus === 'valid') return true
  return props.validationStatus === 'invalid' && hasRowValidationFeedback() && !validationError(index)
}
</script>

<template>
  <div class="annotation-condition-editor">
    <div v-if="conditions.length === 0" class="annotation-condition-list annotation-condition-list-empty">
      <div class="annotation-condition-empty-row">
        <span class="annotation-condition-order">1</span>
        <span class="annotation-condition-empty-text">
          {{ emptyText }}
        </span>
      </div>
    </div>
    <div v-else class="annotation-condition-list">
      <div v-for="(condition, index) in conditions" :key="index" class="annotation-condition-group">
        <div
          class="annotation-condition-row"
          :class="{
            'annotation-condition-row-valid': isConditionRowValid(index),
            'annotation-condition-row-invalid': validationError(index),
          }"
        >
          <span class="annotation-condition-order">{{ index + 1 }}</span>
          <a-select
            :value="selectValue(condition.source_field_name)"
            class="annotation-condition-field"
            allow-clear
            show-search
            option-filter-prop="children"
            option-label-prop="label"
            placeholder="选择展示字段"
            :title="selectedFieldTitle(condition)"
            @change="(value: unknown) => handleFieldChange(index, value)"
          >
            <a-select-option
              v-for="field in fields"
              :key="field.source_field_name"
              :value="field.source_field_name"
              :label="field.label"
              :title="field.title || fieldTooltipText(field)"
            >
              <span class="annotation-field-option" :title="field.title || fieldTooltipText(field)">
                {{ field.label }}
              </span>
            </a-select-option>
          </a-select>
          <a-select
            :value="selectValue(condition.operator)"
            class="annotation-condition-operator"
            :disabled="!condition.source_field_name"
            placeholder="选择条件"
            @change="(value: unknown) => handleOperatorChange(index, value)"
          >
            <a-select-option v-for="operator in operatorOptions(condition)" :key="operator" :value="operator">
              {{ operator }}
            </a-select-option>
          </a-select>
          <a-input
            v-if="!hasOperator(condition)"
            value=""
            disabled
            placeholder="请先选择条件"
          />
          <a-input
            v-else-if="isUnaryOperator(condition.operator)"
            value=""
            disabled
            :placeholder="emptyOperatorPlaceholder(condition)"
          />
          <a-range-picker
            v-else-if="isDateCondition(condition) && isBetweenOperator(condition.operator)"
            class="annotation-condition-value annotation-date-range-picker"
            :value="dateRangeValue(condition)"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :placeholder="['开始日期', '结束日期']"
            :allow-clear="true"
            @change="(...args: [unknown, string[]]) => handleDateRangePickerChange(index, args[0], args[1])"
          >
            <template #separator>
              <span class="annotation-date-range-separator">→</span>
            </template>
          </a-range-picker>
          <a-input
            v-else-if="isDateCondition(condition)"
            :value="condition.filter_value"
            class="annotation-condition-value"
            placeholder="YYYY-MM-DD"
            @input="(event: Event) => handleTextInput(index, 'filter_value', event)"
          />
          <div
            v-else-if="isDecimalCondition(condition) && isBetweenOperator(condition.operator)"
            class="annotation-between-inputs"
          >
            <a-input-number
              :value="numberInputValue(condition.filter_value)"
              class="annotation-condition-value"
              placeholder="下限"
              @change="(value: string | number | null) => handleNumberInputChange(index, 'filter_value', value)"
            />
            <span class="annotation-between-mark" aria-hidden="true"></span>
            <a-input-number
              :value="numberInputValue(condition.filter_value_end)"
              class="annotation-condition-value"
              placeholder="上限"
              @change="(value: string | number | null) => handleNumberInputChange(index, 'filter_value_end', value)"
            />
          </div>
          <a-input-number
            v-else-if="isDecimalCondition(condition)"
            :value="numberInputValue(condition.filter_value)"
            class="annotation-condition-value"
            placeholder="请输入筛选值"
            @change="(value: string | number | null) => handleNumberInputChange(index, 'filter_value', value)"
          />
          <a-select
            v-else-if="isBoolCondition(condition)"
            :value="selectValue(condition.filter_value)"
            class="annotation-condition-value"
            placeholder="请选择 是/否"
            @change="(value: unknown) => handleBoolChange(index, value)"
          >
            <a-select-option value="true">是</a-select-option>
            <a-select-option value="false">否</a-select-option>
          </a-select>
          <a-input
            v-else
            :value="condition.filter_value"
            class="annotation-condition-value"
            placeholder="请输入筛选值"
            @input="(event: Event) => handleTextInput(index, 'filter_value', event)"
          />
          <div class="annotation-condition-actions">
            <a-button
              shape="circle"
              class="annotation-clear-condition-button"
              title="清空筛选条件"
              @click="clearCondition(index)"
            >
              <template #icon><ClearOutlined /></template>
            </a-button>
            <a-button shape="circle" danger title="删除筛选条件" @click="removeCondition(index)">
              <template #icon><DeleteOutlined /></template>
            </a-button>
          </div>
        </div>
        <div v-if="validationError(index)" class="annotation-condition-error">
          {{ displayValidationError(index) }}
        </div>
        <div v-if="index < conditions.length - 1" class="annotation-relation-row">
          <a-select
            :value="condition.logic_relation || 'and'"
            class="annotation-relation-select"
            placeholder="关系"
            @change="(value: unknown) => handleRelationChange(index, value)"
          >
            <a-select-option value="and">且</a-select-option>
            <a-select-option value="or">或</a-select-option>
          </a-select>
        </div>
      </div>
    </div>
    <a-button
      v-if="showAddButton"
      class="annotation-add-condition-button"
      type="dashed"
      :icon="h(PlusOutlined)"
      @click="addCondition"
    >
      新增筛选条件
    </a-button>
  </div>
</template>
