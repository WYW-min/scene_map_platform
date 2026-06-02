<script setup lang="ts">
import { computed, h, ref, watch } from 'vue'
import {
  CalculatorOutlined,
  ClearOutlined,
  DeleteOutlined,
  PlusOutlined,
  RightOutlined,
  SendOutlined,
} from '@ant-design/icons-vue'
import {
  previewAnnotationBatchAssignment,
  publishAnnotationBatch,
  type AnnotationBatchAssignmentPreviewItem,
  type AnnotationBatchListItem,
  type AnnotationBatchPublishPayload,
  type AnnotationConditionPayload,
} from '../../api/annotation'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import ConditionEditor from './ConditionEditor.vue'
import { validateAnnotationCondition } from './conditionContract'
import type { AnnotationFieldOption, TargetUserOption } from './types'

type AssignmentStatus = 'pending' | 'valid' | 'stale' | 'invalid'

type AssignmentDraft = {
  key: number
  targetUserId: string
  targetUserName: string
  assignCount: number | null
  conditions: AnnotationConditionPayload[]
  validationErrors: Record<number, string>
  status: AssignmentStatus
  message: string
  conditionsOpen: boolean
  result?: AnnotationBatchAssignmentPreviewItem
}

const props = defineProps<{
  open: boolean
  batch?: AnnotationBatchListItem | null
  fields: AnnotationFieldOption[]
  users: TargetUserOption[]
  currentUser?: TargetUserOption | null
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  published: [batchId: number]
}>()

const assignments = ref<AssignmentDraft[]>([])
const calculatingIndex = ref<number | null>(null)
const calculatingAll = ref(false)
const submitting = ref(false)
const nextKey = ref(1)
const { runOnce } = useActionGuard()

const fieldByName = computed(() => new Map(props.fields.map((item) => [item.source_field_name, item])))
const calculatedCount = computed(() => assignments.value.filter((item) => item.status === 'valid').length)
const plannedAssignedCount = computed(() =>
  assignments.value.reduce((total, item) => total + (item.status === 'valid' ? item.result?.assigned_count ?? 0 : 0), 0),
)
const remainingCount = computed(() => Math.max(0, (props.batch?.task_total ?? 0) - plannedAssignedCount.value))
const allCalculated = computed(() => assignments.value.length > 0 && assignments.value.every((item) => item.status === 'valid'))
const summaryText = computed(() => {
  if (!props.batch) return '请选择待发布批次'
  if (!assignments.value.length) return '尚未设置分配项'
  if (!calculatedCount.value) return '等待计算分配计划'
  if (remainingCount.value > 0) {
    return `已计算 ${calculatedCount.value}/${assignments.value.length} 项，计划分配 ${plannedAssignedCount.value} 条，默认归创建者 ${remainingCount.value} 条`
  }
  return `已计算 ${calculatedCount.value}/${assignments.value.length} 项，计划分配 ${plannedAssignedCount.value} 条，全部任务已纳入分配计划`
})

watch(
  () => props.open,
  (open) => {
    if (open) reset()
  },
  { immediate: true },
)

function reset() {
  nextKey.value = 1
  assignments.value = [createDraft()]
  calculatingIndex.value = null
  calculatingAll.value = false
  submitting.value = false
}

function defaultUser() {
  const selected = new Set(assignments.value.map((item) => item.targetUserId).filter(Boolean))
  if (props.currentUser?.user_id && !selected.has(props.currentUser.user_id)) return props.currentUser
  return props.users.find((item) => !selected.has(item.user_id)) ?? { user_id: '', display_name: '' }
}

function createDraft(): AssignmentDraft {
  const user = defaultUser()
  return {
    key: nextKey.value++,
    targetUserId: user.user_id,
    targetUserName: user.display_name,
    assignCount: props.batch?.task_total ?? 100,
    conditions: [],
    validationErrors: {},
    status: 'pending',
    message: '',
    conditionsOpen: false,
  }
}

function addAssignment() {
  if (assignments.value.length >= props.users.length && props.users.length > 0) {
    feedback.warning('已无可选被分配人，不能重复选择同一人员', { scope: 'annotation-publish' })
    return
  }
  assignments.value = [...assignments.value, createDraft()]
}

function clearAssignment(index: number) {
  const conditionsOpen = assignments.value[index]?.conditionsOpen ?? false
  assignments.value[index] = {
    ...assignments.value[index],
    targetUserId: '',
    targetUserName: '',
    assignCount: null,
    conditions: [],
    validationErrors: {},
    status: 'pending',
    message: '',
    conditionsOpen,
    result: undefined,
  }
  markFrom(index)
}

function removeAssignment(index: number) {
  if (assignments.value.length <= 1) {
    feedback.warning('至少保留一条分配项', { scope: 'annotation-publish' })
    return
  }
  assignments.value.splice(index, 1)
  markFrom(index)
}

function handleUserChange(index: number, value: unknown) {
  const userId = String(value || '')
  const user = props.users.find((item) => item.user_id === userId)
  assignments.value[index].targetUserId = userId
  assignments.value[index].targetUserName = user?.display_name ?? userId
  markFrom(index)
}

function handleCountChange(index: number, value: number | string | null) {
  const parsed = value === null || value === '' ? null : Number(value)
  assignments.value[index].assignCount = Number.isFinite(parsed) ? parsed : null
  markFrom(index)
}

function handleConditionsChange(index: number, value: AnnotationConditionPayload[]) {
  assignments.value[index].conditions = value
  markFrom(index)
}

function toggleConditions(index: number) {
  assignments.value[index].conditionsOpen = !assignments.value[index].conditionsOpen
}

function markFrom(index: number) {
  assignments.value = assignments.value.map((item, itemIndex) => {
    if (itemIndex < index) return item
    return {
      ...item,
      status: item.result ? 'stale' : 'pending',
      message: '',
      result: itemIndex === index ? undefined : item.result,
    }
  })
}

async function calculateAssignment(index: number) {
  await runOnce(`annotation-publish-preview-${props.batch?.id ?? 'empty'}-${index}`, async () => {
    calculatingIndex.value = index
    try {
      await requestAssignmentPreview(index)
    } finally {
      calculatingIndex.value = null
    }
  })
}

async function calculateAll() {
  await runOnce(`annotation-publish-preview-all-${props.batch?.id ?? 'empty'}`, async () => {
    if (!assignments.value.length) return
    calculatingAll.value = true
    try {
      for (let index = 0; index < assignments.value.length; index += 1) {
        calculatingIndex.value = index
        const ok = await requestAssignmentPreview(index)
        if (!ok) break
      }
    } finally {
      calculatingIndex.value = null
      calculatingAll.value = false
    }
  })
}

async function requestAssignmentPreview(index: number) {
  if (!props.batch) return false
  const payload = buildPayload(index + 1)
  if (!payload) return false
  const resp = await previewAnnotationBatchAssignment(props.batch.id, payload)
  if (resp.code !== 'OK') {
    setInvalid(index, resp.message)
    return false
  }
  for (const item of resp.data.items) {
    const draft = assignments.value[item.assignment_index - 1]
    if (!draft) continue
    draft.status = 'valid'
    draft.result = item
    draft.message = item.insufficient ? '候选少于预期，将按实际候选数分配' : ''
    draft.validationErrors = {}
  }
  assignments.value = assignments.value.map((item, itemIndex) =>
    itemIndex > index && item.result
      ? { ...item, status: 'stale', message: '前序分配项已重新计算，请重新计算当前项' }
      : item,
  )
  return true
}

async function submitPublish() {
  await runOnce(`annotation-publish-submit-${props.batch?.id ?? 'empty'}`, async () => {
    if (!props.batch) return
    const payload = buildPayload(assignments.value.length)
    if (!payload) return
    if (!allCalculated.value) {
      feedback.warning('请先完成全部分配项计算', { scope: 'annotation-publish' })
      return
    }
    submitting.value = true
    try {
      const resp = await publishAnnotationBatch(props.batch.id, payload)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'annotation-publish' })
        return
      }
      const defaultText =
        resp.data.default_assigned_count > 0
          ? `，默认归创建者 ${resp.data.default_assigned_count} 条`
          : ''
      feedback.success(
        `批次已发布，实际分配 ${resp.data.assigned_count} 条${defaultText}`,
        { scope: 'annotation-publish' },
      )
      emit('update:open', false)
      emit('published', props.batch.id)
    } finally {
      submitting.value = false
    }
  })
}

function buildPayload(count: number): AnnotationBatchPublishPayload | null {
  const selected = assignments.value.slice(0, count)
  let hasError = false
  for (const [index, item] of selected.entries()) {
    const error = validateAssignment(item, index)
    if (error) {
      hasError = true
      setInvalid(index, error)
    }
  }
  if (hasError) return null
  return {
    assignments: selected.map((item) => ({
      target_user_id: item.targetUserId,
      target_user_name: item.targetUserName,
      assign_count: Number(item.assignCount),
      conditions: normalizeConditions(item.conditions),
    })),
  }
}

function validateAssignment(item: AssignmentDraft, index: number) {
  item.validationErrors = {}
  if (!item.targetUserId) return `第 ${index + 1} 项请选择被分配人`
  if (assignments.value.some((other, otherIndex) => otherIndex !== index && other.targetUserId === item.targetUserId)) {
    return `第 ${index + 1} 项被分配人已重复，请选择其他人员`
  }
  if (!item.assignCount || item.assignCount <= 0) return `第 ${index + 1} 项请填写预期最大条数`
  if (!Number.isInteger(item.assignCount)) return `第 ${index + 1} 项预期最大条数必须为整数`
  for (const [conditionIndex, condition] of item.conditions.entries()) {
    const field = fieldByName.value.get(condition.source_field_name)
    const error = validateAnnotationCondition(condition, conditionIndex, field)
    if (error) item.validationErrors[conditionIndex + 1] = error
  }
  if (Object.keys(item.validationErrors).length > 0) return `第 ${index + 1} 项任务分配条件未通过校验`
  return ''
}

function normalizeConditions(conditions: AnnotationConditionPayload[]) {
  return conditions.map((condition, index) => {
    const field = fieldByName.value.get(condition.source_field_name)
    return {
      ...condition,
      field_type: field?.field_type ?? condition.field_type,
      logic_relation: index < conditions.length - 1 ? condition.logic_relation || 'and' : '',
      sort_order: index + 1,
    }
  })
}

function setInvalid(index: number, message: string) {
  const item = assignments.value[index]
  if (!item) return
  item.status = 'invalid'
  item.message = message
  if (Object.keys(item.validationErrors).length > 0) item.conditionsOpen = true
  item.result = undefined
}

function statusText(item: AssignmentDraft) {
  if (item.status === 'valid' && item.result) {
    return `已计算 · 预计 ${item.result.assigned_count} 条`
  }
  if (item.status === 'stale') return '需重新计算'
  if (item.status === 'invalid') return Object.keys(item.validationErrors).length ? '条件未通过' : '校验未通过'
  return item.conditions.length ? `待计算 · ${conditionSummary(item)}` : '待计算'
}

function validationStatus(item: AssignmentDraft) {
  if (item.status === 'valid') return 'valid'
  if (item.status === 'invalid' && Object.keys(item.validationErrors).length > 0) return 'invalid'
  return 'pending'
}

function conditionSummary(item: AssignmentDraft) {
  if (item.conditions.length > 0) return `${item.conditions.length} 条`
  return '未设置'
}

function isUserDisabled(userId: string, index: number) {
  return assignments.value.some((item, itemIndex) => itemIndex !== index && item.targetUserId === userId)
}

function cardMessage(item: AssignmentDraft) {
  if (item.status !== 'invalid' || Object.keys(item.validationErrors).length > 0) return ''
  return item.message.replace(/^第\s*\d+\s*项/, '').replace(/^任务分配条件/, '条件')
}
</script>

<template>
  <a-modal
    :open="open"
    title="发布标注批次"
    width="860px"
    wrap-class-name="annotation-create-modal-wrap annotation-publish-modal-wrap"
    :footer="null"
    @cancel="emit('update:open', false)"
  >
    <div class="annotation-publish-modal">
      <div class="annotation-publish-summary">
        <strong class="annotation-publish-summary-title">{{ batch?.batch_name || '-' }}</strong>
        <span>任务 {{ batch?.task_total ?? 0 }} 条</span>
        <span>{{ summaryText }}</span>
      </div>

      <div class="annotation-publish-list">
        <section
          v-for="(assignment, index) in assignments"
          :key="assignment.key"
          class="annotation-publish-card"
          :class="`annotation-publish-card-${assignment.status}`"
        >
          <div class="annotation-publish-card-heading">
            <div class="annotation-publish-card-title-wrap">
              <div class="annotation-publish-card-title">
                <span class="annotation-condition-order">{{ index + 1 }}</span>
                <strong>任务分配项</strong>
                <span
                  class="annotation-condition-validation-status"
                  :class="`annotation-condition-validation-${assignment.status === 'valid' ? 'valid' : assignment.status === 'invalid' ? 'invalid' : 'pending'}`"
                >
                  {{ statusText(assignment) }}
                </span>
              </div>
              <div v-if="cardMessage(assignment)" class="annotation-publish-card-message">
                {{ cardMessage(assignment) }}
              </div>
            </div>
            <div class="annotation-publish-card-actions">
              <a-button shape="circle" title="清空分配项" @click="clearAssignment(index)">
                <template #icon><ClearOutlined /></template>
              </a-button>
              <a-button shape="circle" danger title="删除分配项" @click="removeAssignment(index)">
                <template #icon><DeleteOutlined /></template>
              </a-button>
            </div>
          </div>

          <div class="annotation-publish-control-row">
            <div class="annotation-publish-inline-fields">
              <label class="annotation-publish-inline-field annotation-publish-assignee-field">
                <span>被分配人 <em>*</em></span>
                <a-select
                  :value="assignment.targetUserId || undefined"
                  show-search
                  option-filter-prop="children"
                  placeholder="请选择被分配人"
                  @change="(value: unknown) => handleUserChange(index, value)"
                >
                  <a-select-option
                    v-for="user in users"
                    :key="user.user_id"
                    :value="user.user_id"
                    :disabled="isUserDisabled(user.user_id, index)"
                  >
                    {{ user.display_name }}
                  </a-select-option>
                </a-select>
              </label>
              <label class="annotation-publish-inline-field annotation-publish-count-field">
                <span>预期最大条数 <em>*</em></span>
                <a-input-number
                  class="annotation-count-input"
                  :value="assignment.assignCount"
                  :min="1"
                  :max="10000"
                  placeholder="条数"
                  @change="(value: number | string | null) => handleCountChange(index, value)"
                />
              </label>
            </div>
            <a-button
              class="annotation-calculate-button annotation-publish-calculate-button"
              :loading="calculatingIndex === index"
              :icon="h(CalculatorOutlined)"
              @click="calculateAssignment(index)"
            >
              计算
            </a-button>
          </div>

          <div class="annotation-publish-condition-head" @click="toggleConditions(index)">
            <div class="annotation-publish-condition-title">
              <span
                class="annotation-publish-condition-chevron"
                :class="{ 'annotation-publish-condition-chevron-open': assignment.conditionsOpen }"
              >
                <RightOutlined />
              </span>
              <span>任务分配条件</span>
            </div>
            <span class="annotation-publish-condition-summary">{{ conditionSummary(assignment) }}</span>
          </div>
          <div v-if="assignment.conditionsOpen" class="annotation-publish-condition-body">
            <ConditionEditor
              :conditions="assignment.conditions"
              :fields="fields"
              :empty-text="'未设置任务分配条件，将从当前剩余任务中随机无放回分配。'"
              :validation-errors="assignment.validationErrors"
              :validation-status="validationStatus(assignment)"
              @update:conditions="(value) => handleConditionsChange(index, value)"
            />
          </div>
        </section>
      </div>

      <div class="annotation-publish-footer">
        <a-button class="annotation-add-condition-button" :icon="h(PlusOutlined)" @click="addAssignment">
          增加分配项
        </a-button>
        <div class="annotation-publish-footer-actions">
          <a-button @click="emit('update:open', false)">取消</a-button>
          <a-button
            class="annotation-calculate-button"
            :loading="calculatingAll"
            :icon="h(CalculatorOutlined)"
            @click="calculateAll"
          >
            计算全部
          </a-button>
          <a-button
            type="primary"
            :loading="submitting"
            :disabled="!allCalculated"
            :icon="h(SendOutlined)"
            @click="submitPublish"
          >
            确认发布
          </a-button>
        </div>
      </div>
    </div>
  </a-modal>
</template>
