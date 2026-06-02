<script setup lang="ts">
import { computed, h, reactive, ref, watch } from 'vue'
import {
  CalculatorOutlined,
  CheckOutlined,
  DownOutlined,
  ExperimentOutlined,
  RollbackOutlined,
} from '@ant-design/icons-vue'
import {
  countAnnotationQualityPackage,
  generateAnnotationQualityPackage,
  rejectAnnotationQuality,
  saveAnnotationQuality,
  type AnnotationBatchListItem,
  type AnnotationConditionPayload,
  type AnnotationQualityPackage,
  type AnnotationQualityPackageCount,
  type AnnotationQualityReviewPayload,
} from '../../api/annotation'
import { shortBusinessCode } from '../../utils/businessCode'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import ConditionEditor from './ConditionEditor.vue'
import QualityTaskTable from './QualityTaskTable.vue'
import { validateAnnotationCondition } from './conditionContract'
import type { AnnotationFieldOption } from './types'
import { useQualityFieldResize } from './useQualityFieldResize'

type QualityDecision = 'pass' | 'fail'

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  fields: AnnotationFieldOption[]
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  changed: [batchId: number]
}>()

const loading = ref(false)
const calculating = ref(false)
const submitting = ref(false)
const qualityPackage = ref<AnnotationQualityPackage | null>(null)
const qualityCount = ref<AnnotationQualityPackageCount | null>(null)
const qualityRemarkExpanded = ref(false)
const decisionByTaskId = reactive<Record<number, QualityDecision | undefined>>({})
const conditionValidationErrors = reactive<Record<number, string>>({})
const { runOnce } = useActionGuard()
const {
  qualityFieldGridStyle,
  resetQualityFieldLabelWidth,
  beginQualityFieldResize,
  handleQualityFieldResizeKeydown,
} = useQualityFieldResize()
const form = reactive({
  count: 10,
  qualityRemark: '',
  conditions: [] as AnnotationConditionPayload[],
})

const generationModalOpen = computed(() => props.open && !qualityPackage.value)
const qualityModalOpen = computed(() => props.open && !!qualityPackage.value)
const packageItems = computed(() => qualityPackage.value?.items ?? [])
const qualityTotal = computed(() => qualityPackage.value?.total ?? 0)
const reviewedCount = computed(() => packageItems.value.filter((item) => decisionByTaskId[item.id]).length)
const passCount = computed(() => packageItems.value.filter((item) => decisionByTaskId[item.id] === 'pass').length)
const failCount = computed(() => packageItems.value.filter((item) => decisionByTaskId[item.id] === 'fail').length)
const shouldShowQualityRemark = computed(() => qualityRemarkExpanded.value)
const passRate = computed(() => {
  if (qualityTotal.value <= 0) return 0
  return (passCount.value * 100) / qualityTotal.value
})
const passRateText = computed(() => `${passRate.value.toFixed(1)}%`)
const batchCode = computed(() => qualityPackage.value?.batch_code || props.batch?.batch_code || '-')
const qualityCountText = computed(() => {
  if (!qualityCount.value) return ''
  return `匹配 ${qualityCount.value.matched_count} 条，预计抽取 ${qualityCount.value.expected_count} 条`
})

watch(
  () => props.open,
  (open) => {
    if (open) resetForm()
    else resetForm()
  },
)

watch(
  () => [form.count, JSON.stringify(form.conditions)],
  () => {
    qualityCount.value = null
    clearConditionValidation()
  },
)

function resetForm() {
  form.count = 10
  form.qualityRemark = ''
  form.conditions = []
  qualityPackage.value = null
  qualityCount.value = null
  qualityRemarkExpanded.value = false
  resetQualityFieldLabelWidth()
  clearConditionValidation()
  Object.keys(decisionByTaskId).forEach((key) => delete decisionByTaskId[Number(key)])
}

function closeAll() {
  emit('update:open', false)
}

function backToGeneration() {
  qualityPackage.value = null
  form.qualityRemark = ''
  qualityRemarkExpanded.value = false
  Object.keys(decisionByTaskId).forEach((key) => delete decisionByTaskId[Number(key)])
}

function initQualityDecisions(data: AnnotationQualityPackage) {
  Object.keys(decisionByTaskId).forEach((key) => delete decisionByTaskId[Number(key)])
  data.items.forEach((item) => {
    decisionByTaskId[item.id] = undefined
  })
}

function qualityReviews(): AnnotationQualityReviewPayload[] {
  return packageItems.value.map((item) => ({
    task_id: item.id,
    decision: decisionByTaskId[item.id] || '',
  }))
}

function handleDecisionChange(taskId: number, decision: QualityDecision) {
  decisionByTaskId[taskId] = decision
}

function qualityPayload() {
  return {
    count: form.count,
    conditions: form.conditions,
  }
}

function clearConditionValidation() {
  Object.keys(conditionValidationErrors).forEach((key) => delete conditionValidationErrors[Number(key)])
}

function validateQualityConditions() {
  clearConditionValidation()
  const fieldByName = new Map(props.fields.map((item) => [item.source_field_name, item]))
  form.conditions.forEach((condition, index) => {
    const message = validateAnnotationCondition(condition, index, fieldByName.get(condition.source_field_name))
    if (message) conditionValidationErrors[index + 1] = message
  })
  const firstMessage = Object.values(conditionValidationErrors)[0]
  if (firstMessage) {
    feedback.warning(firstMessage, { scope: 'annotation-quality' })
    return false
  }
  return true
}

async function calculatePackageCount() {
  if (!validateQualityConditions()) return
  await runOnce(`annotation-quality-count-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    calculating.value = true
    try {
      const resp = await countAnnotationQualityPackage(props.batch.id, qualityPayload())
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      qualityCount.value = resp.data
    } finally {
      calculating.value = false
    }
  })
}

async function generatePackage() {
  if (!validateQualityConditions()) return
  await runOnce(`annotation-quality-package-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    loading.value = true
    try {
      const resp = await generateAnnotationQualityPackage(props.batch.id, qualityPayload())
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      qualityPackage.value = resp.data
      initQualityDecisions(resp.data)
      feedback.success(`已生成 ${resp.data.total} 条质检任务`, { scope: 'annotation-quality' })
    } finally {
      loading.value = false
    }
  })
}

async function passQuality() {
  await runOnce(`annotation-quality-pass-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    submitting.value = true
    try {
      const resp = await saveAnnotationQuality(props.batch.id, form.qualityRemark.trim(), qualityReviews())
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      feedback.success('质检已通过', { scope: 'annotation-quality' })
      closeAll()
      emit('changed', props.batch.id)
    } finally {
      submitting.value = false
    }
  })
}

async function rejectQuality() {
  await runOnce(`annotation-quality-reject-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    submitting.value = true
    try {
      const resp = await rejectAnnotationQuality(props.batch.id, form.qualityRemark.trim(), qualityReviews())
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-quality' })
        return
      }
      feedback.success('批次已打回', { scope: 'annotation-quality' })
      closeAll()
      emit('changed', props.batch.id)
    } finally {
      submitting.value = false
    }
  })
}

</script>

<template>
  <a-modal
    :open="generationModalOpen"
    title="生成质检包"
    width="860px"
    :footer="null"
    @cancel="closeAll"
  >
    <div class="annotation-quality-panel">
      <div class="annotation-quality-batch-strip">
        <span>批次ID</span>
        <a-tooltip :title="props.batch?.batch_code" :mouse-enter-delay="0.5">
          <strong>{{ props.batch ? shortBusinessCode(props.batch.batch_code) : '-' }}</strong>
        </a-tooltip>
      </div>
      <div class="annotation-form-grid annotation-quality-generate-grid">
        <label>
          <span>抽样条数</span>
          <a-input-number v-model:value="form.count" :min="1" :max="1000" />
        </label>
      </div>
      <ConditionEditor
        :conditions="form.conditions"
        :fields="fields"
        :validation-errors="conditionValidationErrors"
        :validation-status="Object.keys(conditionValidationErrors).length ? 'invalid' : 'pending'"
        @update:conditions="(value) => (form.conditions = value)"
      />
      <div v-if="qualityCount" class="annotation-quality-count-result">
        <span>计算结果</span>
        <strong>{{ qualityCountText }}</strong>
      </div>
      <div class="annotation-quality-footer">
        <a-button @click="closeAll">取消</a-button>
        <a-button :loading="calculating" :icon="h(CalculatorOutlined)" @click="calculatePackageCount">
          计算
        </a-button>
        <a-button type="primary" :loading="loading" :icon="h(ExperimentOutlined)" @click="generatePackage">
          生成质检包
        </a-button>
      </div>
    </div>
  </a-modal>

  <a-modal
    :open="qualityModalOpen"
    title="质检包详情"
    width="1120px"
    :footer="null"
    @cancel="closeAll"
  >
    <div class="annotation-quality-panel">
      <div class="annotation-quality-summary">
        <div class="annotation-quality-summary-item">
          <span>批次ID</span>
          <a-tooltip :title="batchCode" :mouse-enter-delay="0.5">
            <strong>{{ shortBusinessCode(batchCode) }}</strong>
          </a-tooltip>
        </div>
        <div class="annotation-quality-summary-item">
          <span>质检包数量</span>
          <strong>{{ qualityTotal }} 条</strong>
        </div>
        <div class="annotation-quality-summary-item">
          <span>已质检</span>
          <strong>{{ reviewedCount }} / {{ qualityTotal }}</strong>
        </div>
        <div class="annotation-quality-summary-item">
          <span>质检合格率</span>
          <strong>{{ passRateText }}</strong>
        </div>
      </div>

      <QualityTaskTable
        mode="review"
        :items="packageItems"
        :display-fields="qualityPackage?.display_fields ?? []"
        :loading="loading"
        :decisions="decisionByTaskId"
        :quality-field-grid-style="qualityFieldGridStyle"
        @decision-change="handleDecisionChange"
        @field-resize-start="beginQualityFieldResize"
        @field-resize-reset="resetQualityFieldLabelWidth"
        @field-resize-keydown="handleQualityFieldResizeKeydown"
      />

      <section class="annotation-quality-remark-section" :class="{ 'is-expanded': shouldShowQualityRemark }">
        <button type="button" class="annotation-quality-remark-toggle" @click="qualityRemarkExpanded = !qualityRemarkExpanded">
          <span>备注</span>
          <DownOutlined />
        </button>
        <label v-if="shouldShowQualityRemark" class="annotation-quality-remark">
          <a-textarea
            v-model:value="form.qualityRemark"
            :rows="2"
            placeholder="请填写本次质检备注（非必填，限1000字）"
          />
        </label>
      </section>
      <div class="annotation-quality-footer annotation-modal-footer-actions">
        <div class="annotation-modal-footer-left">
          <a-button @click="closeAll">取消</a-button>
        </div>
        <div class="annotation-modal-footer-right">
          <a-button @click="backToGeneration">重新生成</a-button>
          <a-button danger :loading="submitting" :icon="h(RollbackOutlined)" @click="rejectQuality">打回</a-button>
          <a-button type="primary" :loading="submitting" :icon="h(CheckOutlined)" @click="passQuality">
            质检通过
          </a-button>
        </div>
      </div>
    </div>
  </a-modal>
</template>
