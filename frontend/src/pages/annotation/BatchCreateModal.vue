<script setup lang="ts">
import { computed, h, reactive, ref, watch } from 'vue'
import { CalculatorOutlined, PlusOutlined, SaveOutlined } from '@ant-design/icons-vue'
import {
  countAnnotationSamples,
  createAnnotationBatch,
  type AnnotationBatchDetail,
  type AnnotationConditionPayload,
} from '../../api/annotation'
import FieldError from '../../components/form/FieldError.vue'
import { feedback } from '../../utils/feedback'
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
import ConditionEditor from './ConditionEditor.vue'
import { validateAnnotationCondition } from './conditionContract'
import type { AnnotationFieldOption } from './types'

type ConditionValidationStatus = 'pending' | 'valid' | 'invalid'

const props = defineProps<{
  open: boolean
  projectId?: number
  fields: AnnotationFieldOption[]
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  created: [detail: AnnotationBatchDetail]
}>()

const submitting = ref(false)
const counting = ref(false)
const sampleCount = ref<number | null>(null)
const sectionValidationMessage = ref('')
const conditionValidationStatus = ref<ConditionValidationStatus>('pending')
const conditionValidationErrors = ref<Record<number, string>>({})
const conditionEditorRef = ref<InstanceType<typeof ConditionEditor> | null>(null)
const { runOnce } = useActionGuard()
const fieldErrors = createFieldErrors()
const form = reactive({
  batchName: '',
  description: '',
  limitCount: undefined as number | undefined,
  conditions: [] as AnnotationConditionPayload[],
})

const title = computed(() => '新建标注批次')
const conditionErrorCount = computed(() => Object.keys(conditionValidationErrors.value).length)
const conditionValidationStatusText = computed(() => {
  if (counting.value) return '计算中：正在统计候选样本'
  if (conditionValidationStatus.value === 'pending') {
    return form.conditions.length
      ? `待计算：${form.conditions.length} 条筛选条件，样本数未统计`
      : '待计算：无筛选条件，全量抽样'
  }
  if (conditionValidationStatus.value === 'valid') {
    return `计算正确：预计抽取 ${sampleCount.value ?? 0} 条样本`
  }
  if (form.conditions.length && conditionErrorCount.value) {
    return `计算错误：筛选条件 ${form.conditions.length - conditionErrorCount.value}/${form.conditions.length} 条通过`
  }
  return '计算错误：请修正提示项'
})

watch(
  () => props.open,
  (open) => {
    if (open) resetForm()
  },
)

function resetForm() {
  Object.assign(form, {
    batchName: '',
    description: '',
    limitCount: undefined as number | undefined,
    conditions: [],
  })
  sampleCount.value = null
  resetCalculationState()
  clearFieldErrors(fieldErrors)
}

function updateConditions(value: AnnotationConditionPayload[]) {
  form.conditions = value
  resetCalculationState()
}

function addCondition() {
  conditionEditorRef.value?.addCondition()
}

function resetCalculationState() {
  sampleCount.value = null
  sectionValidationMessage.value = ''
  conditionValidationStatus.value = 'pending'
  conditionValidationErrors.value = {}
}

async function handleSampleCount() {
  await runOnce('annotation-sample-count', async () => {
    const normalized = normalizeConditions()
    if (!normalized) {
      sampleCount.value = null
      return
    }
    sampleCount.value = null
    counting.value = true
    try {
      const resp = await countAnnotationSamples({
        project_id: Number(props.projectId),
        limit_count: Number(form.limitCount),
        conditions: normalized,
      })
      if (resp.code !== 'OK') {
        sampleCount.value = null
        conditionValidationStatus.value = 'invalid'
        sectionValidationMessage.value = resp.message || '候选样本统计失败'
        return
      }
      sampleCount.value = resp.data.count
      conditionValidationStatus.value = 'valid'
    } finally {
      counting.value = false
    }
  })
}

async function submit() {
  await runOnce('annotation-create-submit', async () => {
    if (!props.projectId) {
      feedback.warning('请先选择当前项目', { scope: 'annotation-create' })
      return
    }
    const errors = validateBaseFields(true)
    if (hasFieldErrors(errors)) {
      replaceFieldErrors(fieldErrors, errors)
      feedback.warning(FORM_ERROR_SUMMARY, { scope: 'annotation-create' })
      return
    }
    const normalized = normalizeConditions()
    if (!normalized) return
    submitting.value = true
    try {
      const resp = await createAnnotationBatch({
        project_id: props.projectId,
        batch_name: form.batchName,
        description: form.description,
        limit_count: Number(form.limitCount),
        conditions: normalized,
      })
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-create' })
        return
      }
      feedback.success('标注批次已保存', { scope: 'annotation-create' })
      emit('update:open', false)
      emit('created', resp.data)
    } finally {
      submitting.value = false
    }
  })
}

function normalizeConditions() {
  sectionValidationMessage.value = ''
  conditionValidationErrors.value = {}
  if (!props.projectId) {
    conditionValidationStatus.value = 'invalid'
    sectionValidationMessage.value = '请先选择当前项目'
    return null
  }
  const baseErrors = validateBaseFields(false)
  if (hasFieldErrors(baseErrors)) {
    replaceFieldErrors(fieldErrors, baseErrors)
    conditionValidationStatus.value = 'invalid'
    return null
  }
  clearFieldError(fieldErrors, 'limitCount')
  const fieldByName = new Map(props.fields.map((field) => [field.source_field_name, field]))
  const errors: Record<number, string> = {}
  for (const [index, condition] of form.conditions.entries()) {
    const error = validateAnnotationCondition(condition, index, fieldByName.get(condition.source_field_name))
    if (error) {
      errors[index + 1] = error
    }
  }
  conditionValidationErrors.value = errors
  if (Object.keys(errors).length) {
    conditionValidationStatus.value = 'invalid'
    return null
  }
  return form.conditions.map((condition, index) => {
    const field = fieldByName.get(condition.source_field_name)
    return {
      ...condition,
      field_type: field?.field_type ?? condition.field_type,
      logic_relation: index < form.conditions.length - 1 ? condition.logic_relation || 'and' : '',
      sort_order: index + 1,
    }
  })
}

function validateBaseFields(includeBatchName: boolean) {
  const errors: FieldErrors = {}
  if (includeBatchName && !form.batchName.trim()) {
    errors.batchName = '请填写批次名称'
  }
  if (!Number.isFinite(Number(form.limitCount)) || Number(form.limitCount) < 1) {
    errors.limitCount = '请填写有效的抽取条数'
  }
  return errors
}

watch(
  () => form.limitCount,
  () => {
    clearFieldError(fieldErrors, 'limitCount')
    resetCalculationState()
  },
)
</script>

<template>
  <a-modal
    :open="open"
    :title="title"
    width="760px"
    wrap-class-name="annotation-create-modal-wrap annotation-batch-create-modal-wrap"
    :footer="null"
    @cancel="emit('update:open', false)"
  >
    <div class="annotation-create-section">
      <div class="annotation-create-section-title">基础信息</div>
      <div class="annotation-create-grid">
        <label class="annotation-create-field">
          <span><em>*</em> 批次名称</span>
          <a-input
            v-model:value="form.batchName"
            :status="fieldErrors.batchName ? 'error' : undefined"
            placeholder="请输入批次名称"
            @update:value="clearFieldError(fieldErrors, 'batchName')"
          />
          <FieldError :message="fieldErrors.batchName" />
        </label>
        <label class="annotation-create-field">
          <span><em>*</em> 抽取条数</span>
          <a-input-number
            v-model:value="form.limitCount"
            class="annotation-count-input"
            :status="fieldErrors.limitCount ? 'error' : undefined"
            :min="1"
            :max="10000"
            placeholder="请输入抽取条数"
          />
          <FieldError :message="fieldErrors.limitCount" />
        </label>
        <label class="annotation-create-field annotation-create-wide">
          <span>业务描述</span>
          <a-textarea v-model:value="form.description" :rows="3" placeholder="请输入业务描述（选填）" />
        </label>
      </div>
    </div>

    <div class="annotation-create-section">
      <div class="annotation-create-section-head">
        <div class="annotation-create-section-title-row">
          <div class="annotation-create-section-title">样本筛选条件</div>
          <span
            class="annotation-condition-validation-status"
            :class="`annotation-condition-validation-${counting ? 'pending' : conditionValidationStatus}`"
          >
            {{ conditionValidationStatusText }}
          </span>
        </div>
        <div class="annotation-condition-head-actions">
          <a-button
            class="annotation-calculate-button"
            :loading="counting"
            :icon="h(CalculatorOutlined)"
            @click="handleSampleCount"
          >
            计算
          </a-button>
          <a-button class="annotation-add-condition-button" :icon="h(PlusOutlined)" @click="addCondition">
            增加
          </a-button>
        </div>
      </div>
      <div v-if="sectionValidationMessage" class="annotation-condition-section-error">
        {{ sectionValidationMessage }}
      </div>
      <ConditionEditor
        ref="conditionEditorRef"
        :conditions="form.conditions"
        :fields="fields"
        :show-add-button="false"
        :validation-errors="conditionValidationErrors"
        :validation-status="conditionValidationStatus"
        @update:conditions="updateConditions"
      />
    </div>

    <div class="modal-footer-row">
      <a-button @click="emit('update:open', false)">取消</a-button>
      <a-button type="primary" :loading="submitting" :icon="h(SaveOutlined)" @click="submit">保存</a-button>
    </div>
  </a-modal>
</template>
