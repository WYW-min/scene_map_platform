<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Modal } from 'ant-design-vue'
import {
  closeAnnotationBatch,
  completeAnnotationBatch,
  deleteAnnotationBatch,
  fetchAnnotationBatchAssignmentSummary,
  fetchAnnotationBatches,
  fetchAnnotationOverview,
  type AnnotationBatchAssignmentSummary,
  type AnnotationBatchListItem,
  type AnnotationOverview,
} from '../api/annotation'
import { fetchProjectDetail, fetchProjectOwners, type ProjectDetail } from '../api/projects'
import ModuleWelcomeHeader from '../components/layout/ModuleWelcomeHeader.vue'
import { currentProjectId, hasCurrentProject, loadProjectContext } from '../session/projectContext'
import { hasButton, sessionSnapshot } from '../session/sessionState'
import { feedback } from '../utils/feedback'
import { cleanFieldDisplayName } from '../utils/fieldLabels'
import { useActionGuard } from '../utils/useActionGuard'
import AnnotationBatchManagement from './annotation/AnnotationBatchManagement.vue'
import AnnotationOverviewPanel from './annotation/AnnotationOverviewPanel.vue'
import BatchAssignmentSummaryModal from './annotation/BatchAssignmentSummaryModal.vue'
import BatchCreateModal from './annotation/BatchCreateModal.vue'
import BatchPublishModal from './annotation/BatchPublishModal.vue'
import QualityModal from './annotation/QualityModal.vue'
import { FIELD_KIND_LABELS, normalizeAnnotationFieldKind } from './annotation/conditionContract'
import type { AnnotationBatchFilters, AnnotationFieldOption, TargetUserOption } from './annotation/types'

type AnnotationEntryTab = 'overview' | 'management'

const route = useRoute()
const router = useRouter()
const activeTab = ref<AnnotationEntryTab>(normalizeEntryTab(route.query.tab))
const projectContextReady = ref(false)
const projectDetail = ref<ProjectDetail | null>(null)
const ownerOptions = ref<TargetUserOption[]>([])
const overview = ref<AnnotationOverview | null>(null)
const overviewLoading = ref(false)
const batchLoading = ref(false)
const rows = ref<AnnotationBatchListItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const createOpen = ref(false)
const publishOpen = ref(false)
const qualityOpen = ref(false)
const assignmentSummaryOpen = ref(false)
const assignmentSummaryLoading = ref(false)
const assignmentSummary = ref<AnnotationBatchAssignmentSummary | null>(null)
const selectedBatch = ref<AnnotationBatchListItem | null>(null)
const { runOnce } = useActionGuard()

const filters = reactive<AnnotationBatchFilters>({})

const hasSelectedProject = computed(() => Boolean(currentProjectId.value && hasCurrentProject.value))
const canCreate = computed(() => hasSelectedProject.value && hasButton('button.annotation.create'))
const canPublish = computed(() => hasButton('button.annotation.publish'))
const canComplete = computed(() => hasButton('button.annotation.complete'))
const canQuality = computed(() => hasButton('button.annotation.quality'))
const canClose = computed(() => hasButton('button.annotation.close'))
const canDelete = computed(() => hasButton('button.annotation.delete'))
const emptyText = computed(() => (hasSelectedProject.value ? '暂无标注批次' : '请先创建或选择项目'))
const annotationUserName = computed(() => currentUser().userName || '用户')
const currentTargetUser = computed<TargetUserOption>(() => {
  const user = currentUser()
  return { user_id: user.userId, display_name: user.userName }
})
const currentUserIsAdmin = computed(() => currentRoleCodes().includes('admin'))
const welcomeDateText = computed(() => {
  const now = new Date()
  return `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日`
})
const fieldOptions = computed<AnnotationFieldOption[]>(() => {
  if (!projectDetail.value) return []
  return projectDetail.value.display_fields.map((item) => {
    const alias = cleanFieldDisplayName(item.display_alias, item.source_field_name)
    const fieldKind = normalizeAnnotationFieldKind(item.field_type)
    const field: AnnotationFieldOption = {
      source_field_name: item.source_field_name,
      field_type: fieldKind,
      label: alias,
      title:
        alias === item.source_field_name
          ? `${item.source_field_name}（${FIELD_KIND_LABELS[fieldKind]}）`
          : `${alias}（${item.source_field_name}，${FIELD_KIND_LABELS[fieldKind]}）`,
    }
    return field
  })
})

onMounted(async () => {
  await loadProjectContext()
  activeTab.value = normalizeEntryTab(route.query.tab)
  await reloadProjectScopedData()
  projectContextReady.value = true
})

watch(
  () => route.query.tab,
  (nextTab) => {
    activeTab.value = normalizeEntryTab(nextTab)
  },
)

watch(currentProjectId, async (nextProjectId, previousProjectId) => {
  if (!projectContextReady.value || nextProjectId === previousProjectId) return
  page.value = 1
  resetTransientState()
  await reloadProjectScopedData()
})

function normalizeEntryTab(value: unknown): AnnotationEntryTab {
  return value === 'management' ? 'management' : 'overview'
}

async function reloadProjectScopedData() {
  if (!hasSelectedProject.value || !currentProjectId.value) {
    projectDetail.value = null
    overview.value = null
    rows.value = []
    total.value = 0
    return
  }
  await Promise.all([loadProjectDetail(), loadOverview(), loadBatches(), loadOwners()])
}

async function loadProjectDetail() {
  if (!currentProjectId.value) return
  projectDetail.value = await fetchProjectDetail(currentProjectId.value)
}

async function loadOwners() {
  const users = await fetchProjectOwners()
  ownerOptions.value = users.map((item) => ({
    user_id: item.external_uid,
    display_name: item.display_name,
  }))
}

async function loadOverview() {
  if (!currentProjectId.value) return
  overviewLoading.value = true
  try {
    overview.value = await fetchAnnotationOverview(currentProjectId.value)
  } finally {
    overviewLoading.value = false
  }
}

async function loadBatches() {
  if (!currentProjectId.value) return
  batchLoading.value = true
  try {
    const data = await fetchAnnotationBatches({
      projectId: currentProjectId.value,
      status: filters.status,
      createdBy: filters.createdBy?.trim() || undefined,
      keyword: filters.keyword?.trim() || undefined,
      page: page.value,
      pageSize: pageSize.value,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    batchLoading.value = false
  }
}

function resetFilters() {
  filters.status = undefined
  filters.createdBy = undefined
  filters.keyword = undefined
  page.value = 1
  void loadBatches()
}

function resetTransientState() {
  selectedBatch.value = null
  createOpen.value = false
  publishOpen.value = false
  qualityOpen.value = false
  assignmentSummaryOpen.value = false
  assignmentSummary.value = null
}

async function reloadAfterMutation() {
  await Promise.all([loadOverview(), loadBatches()])
}

function handlePageChange(nextPage: number) {
  page.value = nextPage
  void loadBatches()
}

function handleFilterUpdate<Key extends keyof AnnotationBatchFilters>(key: Key, value: AnnotationBatchFilters[Key]) {
  filters[key] = value
}

function openCreate() {
  if (!canCreate.value) {
    feedback.warning('当前角色无新建标注批次权限', { scope: 'annotation-create' })
    return
  }
  createOpen.value = true
}

function openPublish(batch: AnnotationBatchListItem) {
  selectedBatch.value = batch
  publishOpen.value = true
}

async function openBatchDetail(batchId: number, from: AnnotationEntryTab) {
  await router.push({
    path: `/annotation/batches/${batchId}`,
    query: { from },
  })
}

async function openOverviewBatch(batchId: number) {
  await openBatchDetail(batchId, 'overview')
}

async function openTasks(batch: AnnotationBatchListItem) {
  await openBatchDetail(batch.id, 'management')
}

async function openAssignmentSummary(batch: AnnotationBatchListItem) {
  selectedBatch.value = batch
  assignmentSummaryOpen.value = true
  assignmentSummaryLoading.value = true
  try {
    assignmentSummary.value = await fetchAnnotationBatchAssignmentSummary(batch.id)
  } finally {
    assignmentSummaryLoading.value = false
  }
}

function openQuality(batch: AnnotationBatchListItem) {
  selectedBatch.value = batch
  qualityOpen.value = true
}

function confirmComplete(batch: AnnotationBatchListItem) {
  const ownerOrAdmin = isBatchOwnerOrAdmin(batch)
  if (!ownerOrAdmin && batch.my_task_total <= 0) {
    feedback.warning('当前用户没有分配的标注任务，无法提交完成', { scope: 'annotation-complete' })
    return
  }
  const content = ownerOrAdmin
    ? `确认提交“${batch.batch_name}”的批次标注完成？系统将校验全部任务。`
    : `确认提交“${batch.batch_name}”的个人标注完成？系统将校验分配给你的任务。`
  Modal.confirm({
    title: '标注完成',
    content,
    okText: '确认',
    cancelText: '取消',
    async onOk() {
      await runOnce(`annotation-complete-${batch.id}`, async () => {
        const resp = await completeAnnotationBatch(batch.id)
        if (resp.code !== 'OK') {
          feedback.error(resp.message, { scope: 'annotation-complete' })
          return
        }
        feedback.success(resp.data.batch_completed ? '批次已标注完成' : '个人任务已完成', { scope: 'annotation-complete' })
        await reloadAfterMutation()
      })
    },
  })
}

function confirmClose(batch: AnnotationBatchListItem) {
  if (!isBatchOwnerOrAdmin(batch)) {
    feedback.warning('不是自己创建的标注批次，无权限关闭', { scope: 'annotation-close' })
    return
  }
  Modal.confirm({
    title: '关闭批次',
    content: `确认关闭“${batch.batch_name}”？关闭后不可继续标注。`,
    okText: '关闭',
    cancelText: '取消',
    async onOk() {
      await runBatchAction(`annotation-close-${batch.id}`, async () => closeAnnotationBatch(batch.id))
    },
  })
}

function confirmDelete(batch: AnnotationBatchListItem) {
  Modal.confirm({
    title: '删除批次',
    content: batch.status === 'unpublished' ? '未发布批次删除后不可追溯，确认删除？' : `确认删除“${batch.batch_name}”？`,
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      await runBatchAction(`annotation-delete-${batch.id}`, async () => deleteAnnotationBatch(batch.id))
    },
  })
}

async function runBatchAction(key: string, action: () => Promise<{ code: string; message: string }>) {
  await runOnce(key, async () => {
    const resp = await action()
    if (resp.code !== 'OK') {
      feedback.error(resp.message, { scope: key })
      return
    }
    feedback.success('操作已完成', { scope: key })
    await reloadAfterMutation()
  })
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

function isBatchOwnerOrAdmin(batch: AnnotationBatchListItem) {
  return currentUserIsAdmin.value || batch.created_by_id === currentTargetUser.value.user_id
}

</script>

<template>
  <section class="page-shell scene-page annotation-page">
    <ModuleWelcomeHeader :user-name="annotationUserName" :date-text="welcomeDateText" />

    <a-tabs v-model:active-key="activeTab" class="annotation-tabs">
      <a-tab-pane key="overview" tab="数据概览">
        <AnnotationOverviewPanel :overview="overview" :loading="overviewLoading" @open-batch="openOverviewBatch" />
      </a-tab-pane>

      <a-tab-pane key="management" tab="标注管理">
        <AnnotationBatchManagement
          :filters="filters"
          :rows="rows"
          :total="total"
          :page="page"
          :page-size="pageSize"
          :loading="batchLoading"
          :empty-text="emptyText"
          :can-create="canCreate"
          :can-publish="canPublish"
          :can-complete="canComplete"
          :can-quality="canQuality"
          :can-close="canClose"
          :can-delete="canDelete"
          :current-user-id="currentTargetUser.user_id"
          :is-admin="currentUserIsAdmin"
          @update:status="(value) => handleFilterUpdate('status', value)"
          @update:created-by="(value) => handleFilterUpdate('createdBy', value)"
          @update:keyword="(value) => handleFilterUpdate('keyword', value)"
          @query="loadBatches"
          @reset="resetFilters"
          @create="openCreate"
          @reload="reloadProjectScopedData"
          @page-change="handlePageChange"
          @open-tasks="openTasks"
          @open-assignment-summary="openAssignmentSummary"
          @publish="openPublish"
          @complete="confirmComplete"
          @quality="openQuality"
          @close="confirmClose"
          @delete="confirmDelete"
        />
      </a-tab-pane>
    </a-tabs>

    <BatchCreateModal
      v-model:open="createOpen"
      :project-id="currentProjectId"
      :fields="fieldOptions"
      @created="reloadAfterMutation"
    />
    <BatchAssignmentSummaryModal
      v-model:open="assignmentSummaryOpen"
      :batch="selectedBatch"
      :summary="assignmentSummary"
      :loading="assignmentSummaryLoading"
      :current-user-id="currentTargetUser.user_id"
    />
    <QualityModal
      v-model:open="qualityOpen"
      :batch="selectedBatch"
      :fields="fieldOptions"
      @changed="reloadAfterMutation"
    />
    <BatchPublishModal
      v-model:open="publishOpen"
      :batch="selectedBatch"
      :fields="fieldOptions"
      :users="ownerOptions"
      :current-user="currentTargetUser"
      @published="reloadAfterMutation"
    />
  </section>
</template>
