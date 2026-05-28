<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Modal } from 'ant-design-vue'
import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  DeleteOutlined,
  ExperimentOutlined,
  SendOutlined,
} from '@ant-design/icons-vue'
import {
  completeAnnotationBatch,
  fetchAnnotationBatchDetail,
  fetchAnnotationBatchTasks,
  fetchAnnotationTaskDetail,
  type AnnotationBatchStatus,
  type AnnotationBatchDetail,
  type AnnotationTaskDetail,
  type AnnotationTaskList,
  type AnnotationTaskListItem,
  type AnnotationTaskSortField,
  type AnnotationTaskSortOrder,
} from '../api/annotation'
import { fetchProjectOwners } from '../api/projects'
import { hasButton, sessionSnapshot } from '../session/sessionState'
import { shortBusinessCode } from '../utils/businessCode'
import { feedback } from '../utils/feedback'
import { useActionGuard } from '../utils/useActionGuard'
import AnnotationTaskWorkbench from './annotation/AnnotationTaskWorkbench.vue'
import ConditionExpression from './annotation/ConditionExpression.vue'
import TaskAnnotationModal from './annotation/TaskAnnotationModal.vue'
import TransferModal from './annotation/TransferModal.vue'
import type { TargetUserOption } from './annotation/types'

const route = useRoute()
const router = useRouter()
const batch = ref<AnnotationBatchDetail | null>(null)
const taskList = ref<AnnotationTaskList | null>(null)
const ownerOptions = ref<TargetUserOption[]>([])
const loading = ref(false)
const taskLoading = ref(false)
const taskPage = ref(1)
const taskPageSize = ref(20)
const taskSortField = ref<AnnotationTaskSortField>()
const taskSortOrder = ref<AnnotationTaskSortOrder>()
const selectedTaskKeys = ref<number[]>([])
const selectedTask = ref<AnnotationTaskListItem | null>(null)
const taskDetail = ref<AnnotationTaskDetail | null>(null)
const annotationOpen = ref(false)
const transferOpen = ref(false)
const { runOnce } = useActionGuard()

const ANNOTATABLE_BATCH_STATUSES: AnnotationBatchStatus[] = ['unpublished', 'in_progress', 'rejected']
const TRANSFERABLE_BATCH_STATUSES: AnnotationBatchStatus[] = ['in_progress', 'rejected']
const COMPLETABLE_BATCH_STATUSES: AnnotationBatchStatus[] = ['in_progress', 'rejected']

const hasAssignedTasks = computed(() => (batch.value?.my_task_total ?? 0) > 0)
const currentUserId = computed(() => currentUser().userId)
const currentUserIsAdmin = computed(() => currentRoleCodes().includes('admin'))
const currentUserCanCompleteBatch = computed(
  () => currentUserIsAdmin.value || (!!batch.value && batch.value.created_by_id === currentUserId.value),
)
const canAnnotate = computed(
  () =>
    isBatchStatusIn(ANNOTATABLE_BATCH_STATUSES)
    && (hasButton('button.annotation.annotate') || hasAssignedTasks.value),
)
const canTransfer = computed(
  () =>
    isBatchStatusIn(TRANSFERABLE_BATCH_STATUSES)
    && (hasButton('button.annotation.transfer') || hasAssignedTasks.value),
)
const canComplete = computed(
  () =>
    isBatchStatusIn(COMPLETABLE_BATCH_STATUSES)
    && (currentUserCanCompleteBatch.value || hasAssignedTasks.value),
)
const selectedTasks = computed(() =>
  (taskList.value?.items ?? []).filter((task) => selectedTaskKeys.value.includes(task.id)),
)
const batchId = computed(() => Number(route.params.batchId))

onMounted(async () => {
  await Promise.all([loadOwners(), reloadDetailPage()])
})

watch(batchId, async (nextId, previousId) => {
  if (nextId === previousId) return
  taskPage.value = 1
  taskSortField.value = undefined
  taskSortOrder.value = undefined
  selectedTaskKeys.value = []
  await reloadDetailPage()
})

async function loadOwners() {
  const users = await fetchProjectOwners()
  ownerOptions.value = users.map((item) => ({
    user_id: item.external_uid,
    display_name: item.display_name,
  }))
}

async function reloadDetailPage() {
  if (!Number.isFinite(batchId.value) || batchId.value <= 0) {
    feedback.error('标注批次不存在', { scope: 'annotation-batch-detail' })
    await router.replace('/annotation')
    return
  }
  await Promise.all([loadBatch(), loadTasks()])
}

async function loadBatch() {
  loading.value = true
  try {
    batch.value = await fetchAnnotationBatchDetail(batchId.value)
  } finally {
    loading.value = false
  }
}

async function loadTasks() {
  taskLoading.value = true
  try {
    taskList.value = await fetchAnnotationBatchTasks(
      batchId.value,
      taskPage.value,
      taskPageSize.value,
      taskSortField.value,
      taskSortOrder.value,
    )
  } finally {
    taskLoading.value = false
  }
}

function totalProgressText() {
  if (!batch.value) return '0/0'
  return `${batch.value.annotated_count}/${batch.value.task_total}`
}

function myProgressText() {
  if (!batch.value || batch.value.my_task_total <= 0) return '暂未分配'
  return `${batch.value.my_annotated_count}/${batch.value.my_task_total}`
}

function annotatorText() {
  return batch.value && batch.value.annotator_count > 0 ? `${batch.value.annotator_count} 人` : '-'
}

function sampleConditionText() {
  if (!batch.value) return '-'
  return batch.value.sample_condition_count > 0 ? `${batch.value.sample_condition_count} 条` : '无筛选条件'
}

function sampleTotalText() {
  return `${batch.value?.task_total ?? 0} 条`
}

function statusClass(status?: string) {
  return `annotation-status ${status || ''}`
}

function formatDateTime(value?: string | null) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

function isBatchStatusIn(statuses: AnnotationBatchStatus[]) {
  return !!batch.value && statuses.includes(batch.value.status)
}

function currentUser() {
  const user = sessionSnapshot.value.session?.user ?? {}
  const userId = String(user.uid || user.user_uid || user.user_id || user.id || '')
  const userName = String(user.display_name || user.real_name || user.name || userId || '')
  return { userId, userName }
}

function currentRoleCodes() {
  return (sessionSnapshot.value.session?.roles ?? [])
    .map((role) => String(role.code || role.uid || role.role_code || '').toLowerCase())
    .filter(Boolean)
}

async function handlePageChange(nextPage: number) {
  taskPage.value = nextPage
  await loadTasks()
}

async function handleTaskSortChange(field?: AnnotationTaskSortField, order?: AnnotationTaskSortOrder) {
  taskSortField.value = field
  taskSortOrder.value = order
  taskPage.value = 1
  selectedTaskKeys.value = []
  await loadTasks()
}

async function openAnnotate(task: AnnotationTaskListItem) {
  if (!canAnnotate.value) {
    feedback.warning('当前批次状态不允许标注', { scope: 'annotation-task-action' })
    return
  }
  selectedTask.value = task
  const detail = await fetchAnnotationTaskDetail(task.id)
  taskDetail.value = { ...detail, row_index: task.row_index }
  annotationOpen.value = true
}

function openTransfer(task?: AnnotationTaskListItem) {
  if (!canTransfer.value) {
    feedback.warning('当前批次状态不允许转交', { scope: 'annotation-task-action' })
    return
  }
  selectedTask.value = task ?? null
  transferOpen.value = true
}

async function handleTaskChanged() {
  await Promise.all([loadBatch(), loadTasks()])
}

function confirmComplete() {
  if (!batch.value) return
  const batchCompletion = currentUserCanCompleteBatch.value
  if (!batchCompletion && !hasAssignedTasks.value) {
    feedback.warning('当前用户没有分配的标注任务，无法提交完成', { scope: 'annotation-complete' })
    return
  }
  Modal.confirm({
    title: '标注完成',
    content: batchCompletion
      ? '确认提交批次标注完成？系统将校验全部任务。'
      : '确认提交我的标注完成？系统将校验分配给你的任务。',
    okText: '确认',
    cancelText: '取消',
    async onOk() {
      await runOnce(`annotation-detail-complete-${batch.value?.id ?? 'empty'}`, async () => {
        if (!batch.value) return
        const resp = await completeAnnotationBatch(batch.value.id)
        if (resp.code !== 'OK') {
          feedback.error(resp.message, { scope: 'annotation-complete' })
          return
        }
        feedback.success(resp.data.batch_completed ? '批次已标注完成' : '个人任务已完成', {
          scope: 'annotation-complete',
        })
        await handleTaskChanged()
      })
    },
  })
}

async function goBack() {
  await router.push({
    path: '/annotation',
    query: { tab: normalizeReturnTab(route.query.from) },
  })
}

function normalizeReturnTab(value: unknown) {
  return value === 'management' ? 'management' : 'overview'
}
</script>

<template>
  <section class="page-shell scene-page annotation-page annotation-batch-detail-page">
    <div class="annotation-detail-toolbar">
      <div class="scene-list-title">
        <strong>标注批次详情</strong>
      </div>
    </div>

    <article class="annotation-batch-card-row annotation-batch-detail-row" :aria-busy="loading">
      <div class="annotation-batch-index" aria-hidden="true"></div>

      <div class="annotation-batch-name-cell">
        <span class="annotation-name-button">{{ batch?.batch_name || '-' }}</span>
        <a-tooltip :title="batch?.batch_code">
          <span class="annotation-code">{{ shortBusinessCode(batch?.batch_code) }}</span>
        </a-tooltip>
        <a-tooltip v-if="batch?.description" :title="batch.description">
          <span class="annotation-batch-description">{{ batch.description }}</span>
        </a-tooltip>
      </div>

      <div class="annotation-batch-attribute-group">
        <div class="annotation-batch-info-item">
          <span>标注人员数</span>
          <strong>{{ annotatorText() }}</strong>
        </div>
        <div class="annotation-batch-info-item">
          <span>样本条件</span>
          <a-popover
            v-if="batch && batch.sample_condition_count > 0"
            trigger="hover"
            placement="top"
            overlay-class-name="annotation-condition-expression-popover"
          >
            <template #content>
              <ConditionExpression :conditions="batch.sample_conditions" popover />
            </template>
            <strong class="annotation-batch-condition-link">{{ sampleConditionText() }}</strong>
          </a-popover>
          <strong v-else>{{ sampleConditionText() }}</strong>
        </div>
        <div class="annotation-batch-info-item">
          <span>样本条数</span>
          <strong>{{ sampleTotalText() }}</strong>
        </div>
        <div class="annotation-batch-info-item">
          <span>创建信息</span>
          <strong>{{ batch?.created_by || '-' }}</strong>
          <strong>{{ formatDateTime(batch?.created_at) }}</strong>
        </div>
        <div class="annotation-batch-info-item">
          <span>最近更新</span>
          <strong>{{ batch?.updated_by || '-' }}</strong>
          <strong>{{ formatDateTime(batch?.updated_at) }}</strong>
        </div>
      </div>

      <div class="annotation-batch-progress-card">
        <div class="annotation-batch-progress-block">
          <div class="annotation-batch-progress-meta">
            <span>总任务进度</span>
            <strong>{{ totalProgressText() }}</strong>
          </div>
          <div class="annotation-batch-progress-line">
            <a-progress :percent="batch?.progress || 0" size="small" :show-info="false" />
            <em>{{ Math.round(batch?.progress || 0) }}%</em>
          </div>
        </div>
        <div class="annotation-batch-progress-block annotation-batch-progress-block-mine">
          <div class="annotation-batch-progress-meta">
            <span>我的任务进度</span>
            <strong>{{ myProgressText() }}</strong>
          </div>
          <div class="annotation-batch-progress-line">
            <a-progress :percent="batch?.my_progress || 0" size="small" :show-info="false" />
            <em>{{ Math.round(batch?.my_progress || 0) }}%</em>
          </div>
        </div>
      </div>

      <div class="annotation-batch-status-actions">
        <div class="annotation-batch-status-line">
          <span>当前状态</span>
          <strong :class="statusClass(batch?.status)">{{ batch?.status_label || '-' }}</strong>
        </div>
        <a-space class="annotation-action-buttons">
          <a-button size="small" :icon="h(ArrowLeftOutlined)" @click="goBack">
            返回
          </a-button>
          <a-button
            v-if="batch?.status === 'unpublished'"
            size="small"
            disabled
            :icon="h(SendOutlined)"
          >
            发布
          </a-button>
          <a-button
            v-if="['in_progress', 'rejected'].includes(batch?.status || '')"
            size="small"
            disabled
            :icon="h(CheckCircleOutlined)"
          >
            完成
          </a-button>
          <a-button
            v-if="batch?.status === 'annotation_completed'"
            size="small"
            disabled
            :icon="h(ExperimentOutlined)"
          >
            质检
          </a-button>
          <a-button
            v-if="batch?.status === 'in_progress'"
            size="small"
            disabled
            :icon="h(CloseCircleOutlined)"
          >
            关闭
          </a-button>
          <a-button
            v-if="batch?.status !== 'in_progress'"
            size="small"
            danger
            disabled
            :icon="h(DeleteOutlined)"
          >
            删除
          </a-button>
        </a-space>
      </div>
    </article>

    <section class="annotation-workbench-card">
      <AnnotationTaskWorkbench
        :task-list="taskList"
        :loading="taskLoading"
        :page="taskPage"
        :page-size="taskPageSize"
        :selected-row-keys="selectedTaskKeys"
        :can-annotate="canAnnotate"
        :can-transfer="canTransfer"
        :can-complete="canComplete"
        :sort-field="taskSortField"
        :sort-order="taskSortOrder"
        @page-change="handlePageChange"
        @selection-change="(keys) => (selectedTaskKeys = keys)"
        @sort-change="handleTaskSortChange"
        @annotate="openAnnotate"
        @transfer="openTransfer"
        @batch-transfer="() => openTransfer()"
        @complete="confirmComplete"
        @reload="loadTasks"
      />
    </section>

    <TaskAnnotationModal v-model:open="annotationOpen" :task="taskDetail" @saved="handleTaskChanged" />
    <TransferModal
      v-model:open="transferOpen"
      :batch="batch"
      :task="selectedTask"
      :selected-tasks="selectedTasks"
      :users="ownerOptions"
      @transferred="handleTaskChanged"
    />
  </section>
</template>
