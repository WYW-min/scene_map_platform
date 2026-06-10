<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { CheckCircleOutlined, ClearOutlined, DeleteOutlined, PlusOutlined } from '@ant-design/icons-vue'
import {
  createStandardRule,
  ruleTypeOptions,
  updateStandardRule,
  type RuleCategoryPath,
  type RuleFieldCandidate,
  type StandardRuleDetail,
  type StandardRulePayload,
  type StandardRuleItemPayload,
} from '../../api/standardRules'
import ValidatedFormItem from '../../components/form/ValidatedFormItem.vue'
import {
  isBetweenOperatorValue,
  isUnaryOperatorValue,
  normalizeRuleItemFieldKind,
  validateRuleItemContract,
} from './ruleItemContract'
import { feedback } from '../../utils/feedback'
import { showFeatureUnavailable } from '../../utils/featureUnavailable'
import {
  clearFieldError,
  clearFieldErrors,
  createFieldErrors,
  FORM_ERROR_SUMMARY,
  hasFieldErrors,
  replaceFieldErrors,
  type FieldErrors,
} from '../../utils/formErrors'
import { useActionGuard } from '../../utils/useActionGuard'

const props = defineProps<{
  open: boolean
  mode: 'create' | 'edit'
  projectId?: number
  categoryPaths: RuleCategoryPath[]
  fieldCandidates: RuleFieldCandidate[]
  detail?: StandardRuleDetail | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  saved: [detail: StandardRuleDetail]
}>()

const submitting = ref(false)
const { runOnce: runSubmitOnce } = useActionGuard()
const itemValidationStatus = ref<'pending' | 'valid' | 'invalid'>('pending')
const itemValidationMessage = ref('规则项待校验')
const itemValidationErrors = ref<Record<number, string>>({})
const initialEditSnapshot = ref('')
const fieldErrors = createFieldErrors()
const form = reactive({
  projectId: undefined as number | undefined,
  level1Id: undefined as number | undefined,
  level2Id: undefined as number | undefined,
  tertiaryCategoryId: undefined as number | undefined,
  ruleName: '',
  ruleType: undefined as string | undefined,
  referenceText: '',
  items: [] as StandardRuleItemPayload[],
})

const title = computed(() => (props.mode === 'create' ? '新建标准规则' : '编辑标准规则'))
const effectiveCategoryPaths = computed(() => {
  if (!props.detail) return props.categoryPaths
  if (props.categoryPaths.some((item) => item.level_3_id === props.detail?.level_3_id)) {
    return props.categoryPaths
  }
  return [
    ...props.categoryPaths,
    {
      project_id: props.detail.project_id,
      level_1_id: props.detail.level_1_id,
      level_1_name: props.detail.level_1_name,
      level_2_id: props.detail.level_2_id,
      level_2_name: props.detail.level_2_name,
      level_3_id: props.detail.level_3_id,
      level_3_name: props.detail.level_3_name,
      area: props.detail.area,
    },
  ]
})
const level1Options = computed(() =>
  uniqueCategoryOptions(effectiveCategoryPaths.value, 'level_1_id', 'level_1_name').map((item) => ({
    value: item.id,
    label: item.name,
  })),
)
const level2Options = computed(() =>
  uniqueCategoryOptions(
    effectiveCategoryPaths.value.filter((item) => item.level_1_id === form.level1Id),
    'level_2_id',
    'level_2_name',
  ).map((item) => ({
    value: item.id,
    label: item.name,
  })),
)
const level3Options = computed(() =>
  effectiveCategoryPaths.value
    .filter((item) => item.level_1_id === form.level1Id && item.level_2_id === form.level2Id)
    .map((item) => ({
      value: item.level_3_id,
      label: item.level_3_name,
    })),
)
const weightTotal = computed(() => form.items.reduce((sum, item) => sum + Number(item.weight || 0), 0))
const weightTotalState = computed(() => (weightTotal.value >= 80 && weightTotal.value <= 100 ? 'ok' : 'warn'))
const ruleItemErrorCount = computed(() => Object.keys(itemValidationErrors.value).length)
const itemValidationStatusText = computed(() => {
  const total = form.items.length
  if (itemValidationStatus.value === 'pending') return `待校验：共 ${total} 条`
  const passed = Math.max(total - ruleItemErrorCount.value, 0)
  if (itemValidationStatus.value === 'valid') return `校验通过：${passed}/${total} 条`
  if (itemValidationMessage.value.includes('权重合计')) {
    return `校验未通过：${passed}/${total} 条通过，权重合计异常`
  }
  return `校验未通过：${passed}/${total} 条通过，${ruleItemErrorCount.value} 条异常`
})
const numericOperatorLabel: Record<string, string> = {
  大于: '>',
  大于等于: '>=',
  小于: '<',
  小于等于: '<=',
}
const booleanOptions = [
  { value: 'true', label: '是' },
  { value: 'false', label: '否' },
]

watch(
  () => props.open,
  (open) => {
    if (open) resetForm()
  },
)

watch(
  () => props.fieldCandidates,
  () => {
    if (props.open && props.mode === 'create' && form.items.length === 0) {
      form.items = [makeDefaultItem(1)]
    }
  },
)

watch(
  () => props.categoryPaths,
  () => {
    if (props.open && form.tertiaryCategoryId && (!form.level1Id || !form.level2Id)) {
      syncCategoryLevels(form.tertiaryCategoryId)
    }
  },
)

watch(
  () => form.items,
  () => {
    resetRuleItemValidation()
  },
  { deep: true },
)

function resetForm() {
  clearFieldErrors(fieldErrors)
  initialEditSnapshot.value = ''
  if (props.mode === 'edit' && props.detail) {
    const category = categoryByTertiaryId(props.detail.level_3_id)
    Object.assign(form, {
      projectId: props.detail.project_id,
      level1Id: category?.level_1_id,
      level2Id: category?.level_2_id,
      tertiaryCategoryId: props.detail.level_3_id,
      ruleName: props.detail.rule_name,
      ruleType: props.detail.rule_type,
      referenceText: props.detail.reference_text,
      items: props.detail.current_items.map((item) => ({
        source_field_name: item.source_field_name,
        field_type: item.field_type,
        field_label: item.field_label,
        operator: item.operator,
        compare_value: item.compare_value,
        compare_value_end: item.compare_value_end,
        weight: item.weight,
        logic_relation: item.logic_relation as 'and' | 'or' | '',
        remark: item.remark,
        sort_order: item.sort_order,
      })),
    })
    initialEditSnapshot.value = serializeRulePayload(detailToRulePayload(props.detail))
    resetRuleItemValidation()
    return
  }
  Object.assign(form, {
    projectId: props.projectId,
    level1Id: undefined,
    level2Id: undefined,
    tertiaryCategoryId: undefined,
    ruleName: '',
    ruleType: undefined,
    referenceText: '',
    items: [makeDefaultItem(1)],
  })
  resetRuleItemValidation()
}

function buildRulePayload(): StandardRulePayload {
  return {
    project_id: form.projectId!,
    tertiary_category_id: form.tertiaryCategoryId!,
    rule_name: form.ruleName,
    rule_type: form.ruleType!,
    reference_text: form.referenceText,
    items: form.items,
  }
}

function detailToRulePayload(detail: StandardRuleDetail): StandardRulePayload {
  return {
    project_id: detail.project_id,
    tertiary_category_id: detail.level_3_id,
    rule_name: detail.rule_name,
    rule_type: detail.rule_type,
    reference_text: detail.reference_text,
    items: detail.current_items.map((item) => ({
      source_field_name: item.source_field_name,
      field_type: item.field_type,
      field_label: item.field_label,
      operator: item.operator,
      compare_value: item.compare_value,
      compare_value_end: item.compare_value_end,
      weight: item.weight,
      logic_relation: item.logic_relation,
      remark: item.remark,
      sort_order: item.sort_order,
    })),
  }
}

function serializeRulePayload(payload: StandardRulePayload) {
  const items = payload.items
    .map((item, index) => ({
      source_field_name: String(item.source_field_name ?? '').trim(),
      field_type: String(item.field_type ?? '').trim(),
      field_label: String(item.field_label ?? '').trim(),
      operator: String(item.operator ?? '').trim(),
      compare_value: String(item.compare_value ?? '').trim(),
      compare_value_end: String(item.compare_value_end ?? '').trim(),
      weight: Number(item.weight),
      logic_relation: index < payload.items.length - 1 ? String(item.logic_relation ?? '').trim() : '',
      remark: String(item.remark ?? '').trim(),
      sort_order: index + 1,
    }))
  return JSON.stringify({
    project_id: payload.project_id,
    tertiary_category_id: payload.tertiary_category_id,
    rule_name: payload.rule_name.trim(),
    rule_type: String(payload.rule_type).trim(),
    reference_text: payload.reference_text.trim(),
    items,
  })
}

function isEditPayloadUnchanged(payload: StandardRulePayload) {
  return props.mode === 'edit' && initialEditSnapshot.value === serializeRulePayload(payload)
}

function uniqueCategoryOptions(
  categories: RuleCategoryPath[],
  idKey: 'level_1_id' | 'level_2_id',
  nameKey: 'level_1_name' | 'level_2_name',
) {
  const seen = new Set<number>()
  const options: { id: number; name: string }[] = []
  categories.forEach((item) => {
    const id = item[idKey]
    if (seen.has(id)) return
    seen.add(id)
    options.push({ id, name: item[nameKey] })
  })
  return options
}

function categoryByTertiaryId(tertiaryId?: number) {
  return effectiveCategoryPaths.value.find((item) => item.level_3_id === tertiaryId)
}

function syncCategoryLevels(tertiaryId?: number) {
  const category = categoryByTertiaryId(tertiaryId)
  if (!category) return
  form.level1Id = category.level_1_id
  form.level2Id = category.level_2_id
}

function makeDefaultItem(sortOrder: number): StandardRuleItemPayload {
  return {
    source_field_name: undefined as unknown as string,
    field_type: '',
    field_label: '',
    operator: undefined as unknown as string,
    compare_value: '',
    compare_value_end: '',
    weight: undefined as unknown as number,
    logic_relation: '',
    remark: '',
    sort_order: sortOrder,
  }
}

function handleLevel1Change() {
  clearFieldErrors(fieldErrors, ['categoryPath'])
  form.level2Id = undefined
  form.tertiaryCategoryId = undefined
}

function handleLevel2Change() {
  clearFieldErrors(fieldErrors, ['categoryPath'])
  form.tertiaryCategoryId = undefined
}

function handleReferenceDataClick() {
  showFeatureUnavailable()
}

function fieldByName(name: string) {
  return props.fieldCandidates.find((item) => item.source_field_name === name)
}

function fieldDisplayText(field: RuleFieldCandidate) {
  return field.default_label
    ? `${field.source_field_name}（${field.default_label}）`
    : field.source_field_name
}

function selectedFieldDisplayText(item: StandardRuleItemPayload) {
  const field = fieldByName(item.source_field_name)
  return field ? fieldDisplayText(field) : ''
}

function operatorOptions(item: StandardRuleItemPayload) {
  return fieldByName(item.source_field_name)?.operators ?? []
}

function fieldKind(item: StandardRuleItemPayload) {
  const field = fieldByName(item.source_field_name)
  return normalizeRuleItemFieldKind(field?.field_kind ?? field?.field_type)
}

function operatorLabel(operator: string, item: StandardRuleItemPayload) {
  return fieldKind(item) === 'numeric' ? numericOperatorLabel[operator] ?? operator : operator
}

function isEmptyOperator(item: StandardRuleItemPayload) {
  return isUnaryOperatorValue(item.operator)
}

function emptyOperatorPlaceholder(item: StandardRuleItemPayload) {
  const operator = item.operator === '不为空' ? '不为空' : '为空'
  if (fieldKind(item) !== 'text') {
    return operator === '不为空' ? '匹配非 NULL，无需填写比较值' : '匹配 NULL，无需填写比较值'
  }
  return operator === '不为空'
    ? '匹配非 NULL 且非空字符串，无需填写比较值'
    : '匹配 NULL 或空字符串，无需填写比较值'
}

function isBetweenOperator(item: StandardRuleItemPayload) {
  return isBetweenOperatorValue(item.operator)
}

function isDatetimeItem(item: StandardRuleItemPayload) {
  return fieldKind(item) === 'datetime'
}

function isNumericItem(item: StandardRuleItemPayload) {
  return fieldKind(item) === 'numeric'
}

function isBooleanItem(item: StandardRuleItemPayload) {
  return fieldKind(item) === 'boolean'
}

function hasOperator(item: StandardRuleItemPayload) {
  return Boolean(item.operator)
}

function handleFieldChange(item: StandardRuleItemPayload) {
  const field = fieldByName(item.source_field_name)
  if (!field) {
    item.field_type = ''
    item.field_label = ''
    item.operator = undefined as unknown as string
    item.compare_value = ''
    item.compare_value_end = ''
    return
  }
  item.field_type = field.field_type
  item.field_label = field.default_label
  item.operator = undefined as unknown as string
  item.compare_value = ''
  item.compare_value_end = ''
}

function handleOperatorChange(item: StandardRuleItemPayload) {
  item.compare_value = ''
  item.compare_value_end = ''
}

function numberInputValue(value: string) {
  if (value === undefined || value === null || String(value).trim() === '') return undefined
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : undefined
}

function handleNumberInputChange(
  item: StandardRuleItemPayload,
  key: 'compare_value' | 'compare_value_end',
  value: string | number | null,
) {
  item[key] = value === undefined || value === null ? '' : String(value)
}

function dateRangeValue(item: StandardRuleItemPayload): [string, string] | undefined {
  if (!item.compare_value || !item.compare_value_end) return undefined
  return [item.compare_value, item.compare_value_end]
}

function handleDateRangePickerChange(item: StandardRuleItemPayload, _dates: unknown, dateStrings: string[]) {
  item.compare_value = dateStrings[0] ?? ''
  item.compare_value_end = dateStrings[1] ?? ''
}

function addRuleItem() {
  if (form.items.length === 1 && form.items[0].weight === 100) {
    form.items[0].weight = 60
    form.items[0].logic_relation = 'and'
  } else if (form.items.length > 0 && !form.items[form.items.length - 1].logic_relation) {
    form.items[form.items.length - 1].logic_relation = 'and'
  }
  form.items.push(makeDefaultItem(form.items.length + 1))
  normalizeSortOrders()
}

function removeRuleItem(index: number) {
  if (form.items.length === 1) {
    feedback.warning('至少保留一条规则项', { scope: 'rule-form-items' })
    return
  }
  form.items.splice(index, 1)
  normalizeSortOrders()
}

function clearRuleItem(index: number) {
  form.items[index] = makeDefaultItem(index + 1)
  normalizeSortOrders()
}

function normalizeSortOrders() {
  form.items.forEach((item, index) => {
    item.sort_order = index + 1
    if (index === form.items.length - 1) item.logic_relation = ''
  })
}

function resetRuleItemValidation() {
  itemValidationStatus.value = 'pending'
  itemValidationMessage.value = '规则项待校验'
  itemValidationErrors.value = {}
}

function isRuleItemValidAfterValidation(item: StandardRuleItemPayload) {
  return itemValidationStatus.value !== 'pending' && !itemValidationErrors.value[item.sort_order]
}

function formatRuleItemError(message: string) {
  return message.replace(/^第\s*\d+\s*条规则项：/, '')
}

function runRuleItemValidation() {
  const errors: Record<number, string> = {}
  if (!form.items.length) {
    return {
      valid: false,
      message: '请至少配置一条规则项',
      errors,
    }
  }
  for (let index = 0; index < form.items.length; index += 1) {
    const item = form.items[index]
    const sortOrder = item.sort_order || index + 1
    const weight = Number(item.weight)
    if (item.weight === undefined || item.weight === null || !Number.isFinite(weight)) {
      errors[sortOrder] = `第 ${sortOrder} 条规则项：请填写权重`
      continue
    }
    if (weight < 0 || weight > 100) {
      errors[sortOrder] = `第 ${sortOrder} 条规则项：权重必须在0到100之间`
      continue
    }
    const error = validateRuleItemContract({
      item,
      index,
      total: form.items.length,
      field: fieldByName(item.source_field_name),
    })
    if (error) errors[sortOrder] = error
  }
  const firstError = Object.values(errors)[0]
  if (firstError) {
    return {
      valid: false,
      message: firstError,
      errors,
    }
  }
  if (weightTotal.value < 80 || weightTotal.value > 100) {
    return {
      valid: false,
      message: '规则项权重合计必须在80到100之间',
      errors,
    }
  }
  return {
    valid: true,
    message: '规则项校验通过',
    errors,
  }
}

function validateRuleItems() {
  const result = runRuleItemValidation()
  itemValidationErrors.value = result.errors
  itemValidationStatus.value = result.valid ? 'valid' : 'invalid'
  itemValidationMessage.value = result.message
  return result
}

function validateBeforeSubmit() {
  const errors: FieldErrors = {}
  if (!form.projectId) errors.categoryPath = '请选择所属项目'
  if (!form.level1Id) errors.categoryPath = '请选择一级分类'
  else if (!form.level2Id) errors.categoryPath = '请选择二级分类'
  else if (!form.tertiaryCategoryId) errors.categoryPath = '请选择三级分类'
  if (!form.ruleName.trim()) errors.ruleName = '请填写规则名称'
  if (!form.ruleType) errors.ruleType = '请选择规则类型'
  if (hasFieldErrors(errors)) {
    replaceFieldErrors(fieldErrors, errors)
    return FORM_ERROR_SUMMARY
  }
  clearFieldErrors(fieldErrors)
  const ruleItemValidation = validateRuleItems()
  if (!ruleItemValidation.valid) return ruleItemValidation.message
  return ''
}

async function submit(publish: boolean) {
  await runSubmitOnce('rule-form-submit', async () => {
    if (submitting.value) return
    const error = validateBeforeSubmit()
    if (error) {
      feedback.warning(error, { scope: 'rule-form-submit' })
      return
    }
    normalizeSortOrders()
    const payload = buildRulePayload()
    if (isEditPayloadUnchanged(payload)) {
      feedback.info('未检测到变更', { scope: 'rule-form-submit' })
      return
    }
    submitting.value = true
    try {
      const resp =
        props.mode === 'create'
          ? await createStandardRule({ ...payload, publish })
          : await updateStandardRule(props.detail!.id, payload)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'rule-form-submit' })
        return
      }
      feedback.success(props.mode === 'create' ? '标准规则已创建' : '标准规则已更新', {
        scope: 'rule-form-submit',
      })
      emit('update:open', false)
      emit('saved', resp.data)
    } finally {
      submitting.value = false
    }
  })
}
</script>

<template>
  <a-modal
    :open="open"
    width="1040px"
    :title="title"
    wrap-class-name="rule-form-modal-wrap"
    :closable="!submitting"
    :footer="null"
    :mask-closable="!submitting"
    @update:open="emit('update:open', $event)"
  >
    <section class="rule-form-section">
      <div class="rule-form-section-title">属性信息</div>
      <a-form layout="vertical" class="rule-form-grid">
        <ValidatedFormItem label="规则名称" required :error="fieldErrors.ruleName">
          <a-input
            v-model:value="form.ruleName"
            placeholder="请输入规则名称"
            @update:value="clearFieldError(fieldErrors, 'ruleName')"
          />
        </ValidatedFormItem>
        <ValidatedFormItem label="规则类型" required :error="fieldErrors.ruleType">
          <a-select
            v-model:value="form.ruleType"
            placeholder="请选择规则类型"
            @change="clearFieldError(fieldErrors, 'ruleType')"
          >
            <a-select-option v-for="item in ruleTypeOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </ValidatedFormItem>
        <a-form-item label="参考数据（非必填）">
          <a-button class="rule-reference-button" @click="handleReferenceDataClick">
            <template #icon><PlusOutlined /></template>
            参考数据
          </a-button>
        </a-form-item>
        <ValidatedFormItem
          class="rule-category-flow-field"
          label="场景分类"
          required
          :error="fieldErrors.categoryPath"
        >
          <div class="rule-category-flow">
            <div class="rule-category-step" :class="{ 'rule-category-step-done': form.level1Id }">
              <div class="rule-category-step-label">
                <span>1</span>
                一级分类
              </div>
              <a-select
                v-model:value="form.level1Id"
                allow-clear
                show-search
                option-filter-prop="children"
                placeholder="请选择一级分类"
                @change="handleLevel1Change"
              >
                <a-select-option v-for="item in level1Options" :key="item.value" :value="item.value">
                  {{ item.label }}
                </a-select-option>
              </a-select>
            </div>
            <span
              class="rule-category-arrow"
              :class="{ 'rule-category-arrow-active': form.level1Id }"
              aria-hidden="true"
            >
              <svg viewBox="0 0 44 28" focusable="false">
                <path d="M2 10H20V2L42 14L20 26V18H2Z" />
              </svg>
            </span>
            <div
              class="rule-category-step"
              :class="{
                'rule-category-step-disabled': !form.level1Id,
                'rule-category-step-done': form.level2Id,
              }"
            >
              <div class="rule-category-step-label">
                <span>2</span>
                二级分类
              </div>
              <a-select
                v-model:value="form.level2Id"
                allow-clear
                show-search
                option-filter-prop="children"
                :disabled="!form.level1Id"
                :placeholder="form.level1Id ? '请选择二级分类' : '请先选择一级分类'"
                @change="handleLevel2Change"
              >
                <a-select-option v-for="item in level2Options" :key="item.value" :value="item.value">
                  {{ item.label }}
                </a-select-option>
              </a-select>
            </div>
            <span
              class="rule-category-arrow"
              :class="{ 'rule-category-arrow-active': form.level2Id }"
              aria-hidden="true"
            >
              <svg viewBox="0 0 44 28" focusable="false">
                <path d="M2 10H20V2L42 14L20 26V18H2Z" />
              </svg>
            </span>
            <div
              class="rule-category-step"
              :class="{
                'rule-category-step-disabled': !form.level2Id,
                'rule-category-step-done': form.tertiaryCategoryId,
              }"
            >
              <div class="rule-category-step-label">
                <span>3</span>
                三级分类
              </div>
              <a-select
                v-model:value="form.tertiaryCategoryId"
                allow-clear
                show-search
                option-filter-prop="children"
                :disabled="!form.level2Id"
                :placeholder="form.level2Id ? '请选择三级分类' : '请先选择二级分类'"
                @change="clearFieldError(fieldErrors, 'categoryPath')"
              >
                <a-select-option v-for="item in level3Options" :key="item.value" :value="item.value">
                  {{ item.label }}
                </a-select-option>
              </a-select>
            </div>
          </div>
        </ValidatedFormItem>
      </a-form>
    </section>

    <section class="rule-form-section rule-business-section">
      <div class="rule-form-section-title">业务信息</div>
      <div class="rule-item-head">
        <div>
          <strong>规则项</strong>
          <span :class="`rule-weight-${weightTotalState}`">
            权重合计：{{ weightTotal }}%（需在80%-100%之间）
          </span>
          <span
            class="rule-validation-status"
            :class="`rule-validation-${itemValidationStatus}`"
            :title="itemValidationStatusText"
          >
            {{ itemValidationStatusText }}
          </span>
        </div>
        <div class="rule-item-head-actions">
          <a-button class="rule-validate-item-button" @click="validateRuleItems()">
            <template #icon><CheckCircleOutlined /></template>
            校验
          </a-button>
          <a-button class="rule-add-item-button" @click="addRuleItem">
            <template #icon><PlusOutlined /></template>
            增加
          </a-button>
        </div>
      </div>

      <div class="rule-item-list">
        <div
          v-for="(item, index) in form.items"
          :key="index"
          class="rule-item-group"
          :class="{
            'rule-item-group-valid': isRuleItemValidAfterValidation(item),
            'rule-item-group-invalid': itemValidationErrors[item.sort_order],
          }"
        >
          <div class="rule-item-row">
            <span class="rule-item-order">{{ index + 1 }}</span>
            <a-select
              v-model:value="item.source_field_name"
              allow-clear
              show-search
              option-filter-prop="children"
              option-label-prop="label"
              placeholder="选择规则项（字段）"
              :title="selectedFieldDisplayText(item)"
              @change="handleFieldChange(item)"
            >
              <a-select-option
                v-for="field in fieldCandidates"
                :key="field.source_field_name"
                :value="field.source_field_name"
                :label="field.source_field_name"
                :title="fieldDisplayText(field)"
              >
                <span class="rule-field-option" :title="fieldDisplayText(field)">
                  <span>{{ field.source_field_name }}</span>
                </span>
              </a-select-option>
            </a-select>
            <a-select
              v-model:value="item.operator"
              :disabled="!item.source_field_name"
              placeholder="选择条件"
              @change="handleOperatorChange(item)"
            >
              <a-select-option v-for="operator in operatorOptions(item)" :key="operator" :value="operator">
                {{ operatorLabel(operator, item) }}
              </a-select-option>
            </a-select>
            <a-input
              v-if="!hasOperator(item)"
              value=""
              disabled
              placeholder="请先选择条件"
            />
            <a-input
              v-else-if="isEmptyOperator(item)"
              value=""
              disabled
              :placeholder="emptyOperatorPlaceholder(item)"
            />
            <a-range-picker
              v-else-if="isDatetimeItem(item) && isBetweenOperator(item)"
              class="rule-condition-control rule-date-range-picker"
              :value="dateRangeValue(item)"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              :placeholder="['开始日期', '结束日期']"
              :allow-clear="true"
              @change="(...args: [unknown, string[]]) => handleDateRangePickerChange(item, args[0], args[1])"
            >
              <template #separator>
                <span class="rule-date-range-separator">→</span>
              </template>
            </a-range-picker>
            <a-input
              v-else-if="isDatetimeItem(item)"
              v-model:value="item.compare_value"
              class="rule-condition-control"
              placeholder="YYYY-MM-DD"
            />
            <div v-else-if="isNumericItem(item) && isBetweenOperator(item)" class="rule-between-inputs">
              <a-input-number
                :value="numberInputValue(item.compare_value)"
                class="rule-condition-control"
                placeholder="下限"
                @change="(value: string | number | null) => handleNumberInputChange(item, 'compare_value', value)"
              />
              <span class="rule-between-mark" aria-hidden="true"></span>
              <a-input-number
                :value="numberInputValue(item.compare_value_end)"
                class="rule-condition-control"
                placeholder="上限"
                @change="(value: string | number | null) => handleNumberInputChange(item, 'compare_value_end', value)"
              />
            </div>
            <a-input-number
              v-else-if="isNumericItem(item)"
              :value="numberInputValue(item.compare_value)"
              class="rule-condition-control"
              placeholder="请输入比较值"
              @change="(value: string | number | null) => handleNumberInputChange(item, 'compare_value', value)"
            />
            <a-select
              v-else-if="isBooleanItem(item)"
              v-model:value="item.compare_value"
              class="rule-condition-control"
              placeholder="请选择 是/否"
            >
              <a-select-option v-for="option in booleanOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </a-select-option>
            </a-select>
            <a-input v-else v-model:value="item.compare_value" placeholder="请输入比较值" />
            <div class="rule-weight-cell">
              <span class="rule-weight-multiply">×</span>
              <span class="rule-weight-label">权重</span>
              <a-input-number
                v-model:value="item.weight"
                :min="0"
                :max="100"
                class="rule-weight-input"
                placeholder="0~100"
              />
              <span class="rule-weight-percent">%</span>
            </div>
            <div class="rule-item-actions">
              <a-button
                shape="circle"
                class="rule-clear-item-button"
                title="清空规则项"
                @click="clearRuleItem(index)"
              >
                <template #icon><ClearOutlined /></template>
              </a-button>
              <a-button
                shape="circle"
                danger
                :title="form.items.length === 1 ? '至少保留一条规则项' : '删除规则项'"
                @click="removeRuleItem(index)"
              >
                <template #icon><DeleteOutlined /></template>
              </a-button>
            </div>
          </div>
          <div v-if="itemValidationErrors[item.sort_order]" class="rule-item-error">
            {{ formatRuleItemError(itemValidationErrors[item.sort_order]) }}
          </div>
          <div v-if="index < form.items.length - 1" class="rule-relation-row">
            <a-select v-model:value="item.logic_relation" class="rule-relation-select" placeholder="关系">
              <a-select-option value="and">且</a-select-option>
              <a-select-option value="or">或</a-select-option>
            </a-select>
          </div>
        </div>
      </div>

      <a-form layout="vertical" class="rule-remark-form">
        <a-form-item label="备注">
          <a-textarea
            v-model:value="form.referenceText"
            :maxlength="200"
            :rows="3"
            show-count
            placeholder="请输入备注（选填，不超过200字）"
          />
        </a-form-item>
      </a-form>
    </section>

    <div class="modal-footer-row">
      <a-button :disabled="submitting" @click="emit('update:open', false)">取消</a-button>
      <template v-if="mode === 'create'">
        <a-button :loading="submitting" @click="submit(false)">保存</a-button>
        <a-button type="primary" :loading="submitting" @click="submit(true)">保存并发布</a-button>
      </template>
      <a-button v-else type="primary" :loading="submitting" @click="submit(false)">确认</a-button>
    </div>
  </a-modal>
</template>
