<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Modal } from 'ant-design-vue'
import {
  completeAnnotationAssignment,
  completeAnnotationBatch,
  fetchAnnotationBatchDetail,
  fetchAnnotationBatchTasks,
  fetchAnnotationTaskDetail,
  type AnnotationBatchStatus,
  type AnnotationBatchDetail,
  type AnnotationTaskScope,
  type AnnotationTaskDetail,
  type AnnotationTaskList,
  type AnnotationTaskListItem,
  type AnnotationTaskSortField,
  type AnnotationTaskSortOrder,
} from '../api/annotation'
import { fetchProjectOwners } from '../api/projects'
import { hasButton, sessionSnapshot } from '../session/sessionState'
import { feedback } from '../utils/feedback'
import { useActionGuard } from '../utils/useActionGuard'
import AnnotationBatchCard from './annotation/AnnotationBatchCard.vue'
import AnnotationTaskWorkbench from './annotation/AnnotationTaskWorkbench.vue'
import QualityDetailModal from './annotation/QualityDetailModal.vue'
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
const taskScope = ref<AnnotationTaskScope>('mine')
const taskSortField = ref<AnnotationTaskSortField>()
const taskSortOrder = ref<AnnotationTaskSortOrder>()
const selectedTaskKeys = ref<number[]>([])
const selectedTask = ref<AnnotationTaskListItem | null>(null)
const taskDetail = ref<AnnotationTaskDetail | null>(null)
const annotationOpen = ref(false)
const transferOpen = ref(false)
const qualityDetailOpen = ref(false)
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
const canToggleTaskScope = computed(() => currentUserCanCompleteBatch.value)
const taskScopeForRequest = computed<AnnotationTaskScope>(() => (canToggleTaskScope.value ? taskScope.value : 'mine'))
const canPublish = computed(() => hasButton('button.annotation.publish'))
const canCompleteBatch = computed(() =>
  hasButton('button.annotation.batch.complete') && currentUserCanCompleteBatch.value,
)
const canCompletePersonal = computed(() =>
  hasButton('button.annotation.assignment.complete') && hasAssignedTasks.value,
)
const canQuality = computed(() => hasButton('button.annotation.quality'))
const canClose = computed(() => hasButton('button.annotation.close'))
const canDelete = computed(() => hasButton('button.annotation.delete'))
const canAnnotate = computed(
  () =>
    isBatchStatusIn(ANNOTATABLE_BATCH_STATUSES)
    && hasButton('button.annotation.annotate')
    && (currentUserCanCompleteBatch.value || hasAssignedTasks.value),
)
const canTransfer = computed(
  () =>
    isBatchStatusIn(TRANSFERABLE_BATCH_STATUSES)
    && hasButton('button.annotation.transfer')
    && (currentUserCanCompleteBatch.value || hasAssignedTasks.value),
)
const canComplete = computed(
  () =>
    isBatchStatusIn(COMPLETABLE_BATCH_STATUSES)
    && (canCompleteBatch.value || canCompletePersonal.value),
)
const selectedTasks = computed(() =>
  (taskList.value?.items ?? []).filter((task) => selectedTaskKeys.value.includes(task.id)),
)
const batchId = computed(() => Number(route.params.batchId))
const rejectReasonText = computed(() => {
  const reason = batch.value?.latest_reject_reason?.trim()
  return reason || '未填写打回原因'
})
const canViewQualityDetail = computed(() =>
  ['rejected', 'quality_completed'].includes(batch.value?.status || ''),
)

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
    await router.replace('/annotation/batches')
    return
  }
  await loadBatch()
  resetTaskScopeForCurrentUser()
  await loadTasks()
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
      taskScopeForRequest.value,
    )
  } finally {
    taskLoading.value = false
  }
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

async function handleTaskScopeChange(scope: AnnotationTaskScope) {
  if (!canToggleTaskScope.value) return
  taskScope.value = scope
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

function openQualityDetail() {
  if (!canViewQualityDetail.value) return
  qualityDetailOpen.value = true
}

async function handleTaskChanged() {
  await loadBatch()
  if (!canToggleTaskScope.value) taskScope.value = 'mine'
  await loadTasks()
}

function resetTaskScopeForCurrentUser() {
  const routeScope = normalizeTaskScope(route.query.task_scope)
  taskScope.value = canToggleTaskScope.value && routeScope !== 'mine' ? 'all' : 'mine'
}

function normalizeTaskScope(value: unknown): AnnotationTaskScope | undefined {
  if (value === 'all' || value === 'mine') return value
  return undefined
}

function confirmComplete() {
  if (!batch.value) return
  const batchCompletion = canCompleteBatch.value
  if (!batchCompletion && !canCompletePersonal.value) {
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
        const resp = batchCompletion
          ? await completeAnnotationBatch(batch.value.id)
          : await completeAnnotationAssignment(batch.value.id)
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
  await router.push(normalizeReturnPath(route.query.from))
}

function normalizeReturnPath(value: unknown) {
  return value === 'overview' ? '/annotation/overview' : '/annotation/batches'
}
</script>

<template>
  <section class="page-shell scene-page annotation-page annotation-batch-detail-page">
    <div class="annotation-detail-toolbar">
      <div class="scene-list-title">
        <strong>标注批次详情</strong>
      </div>
    </div>

    <AnnotationBatchCard
      mode="detail"
      :record="batch"
      :busy="loading"
      :can-publish="canPublish"
      :can-complete-batch="canCompleteBatch"
      :can-complete-personal="canCompletePersonal"
      :can-quality="canQuality"
      :can-close="canClose"
      :can-delete="canDelete"
      :current-user-id="currentUserId"
      :is-admin="currentUserIsAdmin"
      @quality-detail="openQualityDetail"
      @back="goBack"
    />

    <section v-if="batch?.status === 'rejected'" class="annotation-reject-reason-card">
      <strong>打回原因</strong>
      <p>{{ rejectReasonText }}</p>
    </section>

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
        :task-scope="taskScopeForRequest"
        :can-toggle-task-scope="canToggleTaskScope"
        :sort-field="taskSortField"
        :sort-order="taskSortOrder"
        @page-change="handlePageChange"
        @selection-change="(keys) => (selectedTaskKeys = keys)"
        @sort-change="handleTaskSortChange"
        @task-scope-change="handleTaskScopeChange"
        @annotate="openAnnotate"
        @transfer="openTransfer"
        @batch-transfer="() => openTransfer()"
        @complete="confirmComplete"
        @reload="loadTasks"
      />
    </section>

    <TaskAnnotationModal v-model:open="annotationOpen" :task="taskDetail" @saved="handleTaskChanged" />
    <QualityDetailModal
      v-model:open="qualityDetailOpen"
      :batch="batch"
    />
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
