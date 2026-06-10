<script setup lang="ts">
import { computed, h, onMounted, reactive, ref, watch } from 'vue'
import { Modal } from 'ant-design-vue'
import {
  deleteStandardRule,
  fetchRuleCategoryPaths,
  fetchRuleFieldCandidates,
  fetchStandardRuleFilterOptions,
  fetchStandardRuleDetail,
  fetchStandardRules,
  offlineStandardRule,
  publishStandardRule,
  type RuleCategoryPath,
  type RuleFieldCandidate,
  type RuleStatus,
  type StandardRuleFilterOptions,
  type StandardRuleDetail,
  type StandardRuleListItem,
} from '../api/standardRules'
import {
  currentProjectId,
  hasCurrentProject,
  loadProjectContext,
} from '../session/projectContext'
import { hasButton } from '../session/sessionState'
import { feedback } from '../utils/feedback'
import { showFeatureUnavailable } from '../utils/featureUnavailable'
import RuleCardList from './standard-rules/RuleCardList.vue'
import RuleDetailModal from './standard-rules/RuleDetailModal.vue'
import RuleFilterPanel from './standard-rules/RuleFilterPanel.vue'
import RuleFormModal from './standard-rules/RuleFormModal.vue'
import RuleImportModal from './standard-rules/RuleImportModal.vue'

const categoryPaths = ref<RuleCategoryPath[]>([])
const fieldCandidates = ref<RuleFieldCandidate[]>([])
const rows = ref<StandardRuleListItem[]>([])
const filterOptions = ref<StandardRuleFilterOptions>(emptyFilterOptions())
const total = ref(0)
const loading = ref(false)
const ruleDetailCache = reactive<Record<number, StandardRuleDetail>>({})
const page = ref(1)
const pageSize = ref(10)
const projectContextReady = ref(false)

const filters = reactive<{
  level1Id?: number
  level2Id?: number
  level3Id?: number
  area?: string
  status?: RuleStatus
  createdBy?: string
  keyword?: string
}>({
  level1Id: undefined,
  level2Id: undefined,
  level3Id: undefined,
  area: undefined,
  status: undefined,
  createdBy: undefined,
  keyword: undefined,
})

const createOpen = ref(false)
const editOpen = ref(false)
const detailOpen = ref(false)
const importOpen = ref(false)
const selectedDetail = ref<StandardRuleDetail | null>(null)
const statusActionLockedRuleIds = ref<Set<number>>(new Set())

const hasSelectedProject = computed(() => Boolean(currentProjectId.value && hasCurrentProject.value))
const canCreate = computed(() => hasSelectedProject.value && hasButton('button.standard_library.create'))
const canImport = computed(() => hasSelectedProject.value && hasButton('button.standard_library.import'))
const canEdit = computed(() => hasButton('button.standard_library.edit'))
const canChangeStatus = computed(() => hasButton('button.standard_library.status'))
const canDelete = computed(() => hasButton('button.standard_library.delete'))
const ruleListEmptyText = computed(() => (hasSelectedProject.value ? '暂无标准规则' : '请先创建或选择项目'))
const ruleNameOptions = computed(() =>
  uniqueOptions(filterOptions.value.rule_names),
)
const statusOptions = computed(() =>
  filterOptions.value.statuses.map((item) => ({
    label: item.status_label,
    value: item.status,
  })),
)
const level1Options = computed(() =>
  uniqueBy(filterOptions.value.category_paths, 'level_1_id').map((item) => ({
    label: item.level_1_name,
    value: item.level_1_id,
  })),
)
const level2Options = computed(() =>
  filters.level1Id
    ? uniqueBy(
        filterOptions.value.category_paths.filter((item) => item.level_1_id === filters.level1Id),
        'level_2_id',
      ).map((item) => ({ label: item.level_2_name, value: item.level_2_id }))
    : [],
)
const level3Options = computed(() =>
  filters.level2Id
    ? filterOptions.value.category_paths
        .filter((item) => item.level_2_id === filters.level2Id)
        .map((item) => ({ label: item.level_3_name, value: item.level_3_id }))
    : [],
)
const areaOptions = computed(() =>
  uniqueBy(
    filterOptions.value.category_paths.filter((item) => {
      if (filters.level1Id && item.level_1_id !== filters.level1Id) return false
      if (filters.level2Id && item.level_2_id !== filters.level2Id) return false
      if (filters.level3Id && item.level_3_id !== filters.level3Id) return false
      return true
    }),
    'area',
  ).map((item) => ({ label: item.area, value: item.area })),
)
const createdByOptions = computed(() =>
  uniqueOptions(filterOptions.value.created_by),
)

onMounted(async () => {
  await loadProjectContext()
  await Promise.all([loadProjectDependentOptions(), loadRows()])
  projectContextReady.value = true
})

watch(currentProjectId, async (nextProjectId, previousProjectId) => {
  if (!projectContextReady.value || nextProjectId === previousProjectId) return
  resetFilters(false)
  clearRuleDetailCache()
  await Promise.all([loadProjectDependentOptions(), loadRows()])
})

async function loadProjectDependentOptions() {
  if (!hasSelectedProject.value) {
    categoryPaths.value = []
    fieldCandidates.value = []
    filterOptions.value = emptyFilterOptions()
    return
  }
  const [nextCategoryPaths, nextFieldCandidates, nextFilterOptions] = await Promise.all([
    fetchRuleCategoryPaths(currentProjectId.value!),
    fetchRuleFieldCandidates(currentProjectId.value!),
    fetchStandardRuleFilterOptions(currentProjectId.value!),
  ])
  categoryPaths.value = nextCategoryPaths
  fieldCandidates.value = nextFieldCandidates
  filterOptions.value = nextFilterOptions
}

async function refreshRuleFilterOptions() {
  if (!hasSelectedProject.value) {
    filterOptions.value = emptyFilterOptions()
    return
  }
  filterOptions.value = await fetchStandardRuleFilterOptions(currentProjectId.value!)
}

async function loadRows() {
  if (!hasSelectedProject.value) {
    rows.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await fetchStandardRules({
      projectId: currentProjectId.value!,
      level1Id: filters.level1Id,
      level2Id: filters.level2Id,
      level3Id: filters.level3Id,
      area: filters.area,
      status: filters.status,
      createdBy: filters.createdBy?.trim() || undefined,
      keyword: filters.keyword?.trim() || undefined,
      page: page.value,
      pageSize: pageSize.value,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function reloadRuleData() {
  clearRuleDetailCache()
  await Promise.all([loadProjectDependentOptions(), loadRows()])
}

function handleLevel1Change() {
  filters.level2Id = undefined
  filters.level3Id = undefined
  filters.area = undefined
}

function handleLevel2Change() {
  filters.level3Id = undefined
  filters.area = undefined
}

function handleLevel3Change() {
  filters.area = undefined
}

function resetFilters(reload = true) {
  filters.level1Id = undefined
  filters.level2Id = undefined
  filters.level3Id = undefined
  filters.area = undefined
  filters.status = undefined
  filters.createdBy = undefined
  filters.keyword = undefined
  page.value = 1
  if (reload) void loadRows()
}

function handlePageChange(nextPage: number) {
  page.value = nextPage
  void loadRows()
}

function clearRuleDetailCache() {
  Object.keys(ruleDetailCache).forEach((key) => {
    delete ruleDetailCache[Number(key)]
  })
}

function clearRuleDetailCacheById(ruleId: number) {
  delete ruleDetailCache[ruleId]
}

function patchRuleRow(ruleId: number, patch: Partial<StandardRuleListItem>) {
  rows.value = rows.value.map((item) => (item.id === ruleId ? { ...item, ...patch } : item))
  if (patch.status && patch.status_label) {
    ensureStatusFilterOption(patch.status, patch.status_label)
  }
}

function removeRuleRow(ruleId: number) {
  rows.value = rows.value.filter((item) => item.id !== ruleId)
  total.value = Math.max(total.value - 1, 0)
}

async function handleRuleSaved(detail: StandardRuleDetail) {
  ruleDetailCache[detail.id] = detail
  if (rows.value.some((item) => item.id === detail.id)) {
    patchRuleRow(detail.id, detail)
    selectedDetail.value = detail
    await refreshRuleFilterOptions()
    return
  }
  await reloadRuleData()
}

function openCreate() {
  if (!canCreate.value) {
    feedback.warning('当前角色无快速创建规则权限', { scope: 'standard-rule-create' })
    return
  }
  if (!categoryPaths.value.length) {
    feedback.warning('当前项目暂无已上线三级分类，请先维护场景信息', { scope: 'standard-rule-create' })
    return
  }
  if (!fieldCandidates.value.length) {
    feedback.warning('当前项目暂无数据源字段，请先维护项目信息', { scope: 'standard-rule-create' })
    return
  }
  selectedDetail.value = null
  createOpen.value = true
}

async function openDetail(record: StandardRuleListItem) {
  selectedDetail.value = await loadRuleDetail(record)
  detailOpen.value = true
}

async function openEdit(record: StandardRuleListItem) {
  if (!canEdit.value) {
    feedback.warning('当前角色无编辑规则权限', { scope: 'standard-rule-edit' })
    return
  }
  selectedDetail.value = await loadRuleDetail(record)
  editOpen.value = true
}

function openEditFromDetail() {
  if (!canEdit.value) {
    feedback.warning('当前角色无编辑规则权限', { scope: 'standard-rule-edit' })
    return
  }
  detailOpen.value = false
  editOpen.value = true
}

async function loadRuleDetail(record: StandardRuleListItem) {
  if (!ruleDetailCache[record.id]) {
    ruleDetailCache[record.id] = await fetchStandardRuleDetail(record.id)
  }
  return ruleDetailCache[record.id]
}

function confirmPublish(record: StandardRuleListItem) {
  if (!canChangeStatus.value) {
    feedback.warning('当前角色无规则状态变更权限', { scope: 'standard-rule-status' })
    return
  }
  if (statusActionLockedRuleIds.value.has(record.id)) {
    feedback.warning('标准规则状态正在变更，请稍候', {
      key: `standard-rule-status-action-${record.id}`,
    })
    return
  }
  lockRuleStatusAction(record.id)
  const title = '发布标准规则'
  Modal.confirm({
    title,
    content: `确认发布“${record.rule_name}”？`,
    okText: '确认',
    cancelText: '取消',
    onCancel() {
      unlockRuleStatusAction(record.id)
    },
    async onOk() {
      try {
        const resp = await publishStandardRule(record.id)
        if (resp.code !== 'OK') {
          feedback.error(resp.message, { key: `standard-rule-status-action-${record.id}` })
          return
        }
        feedback.success('标准规则已发布', {
          key: `standard-rule-status-action-${record.id}`,
        })
        patchRuleRow(record.id, resp.data)
        clearRuleDetailCacheById(record.id)
        if (selectedDetail.value?.id === record.id) {
          selectedDetail.value = { ...selectedDetail.value, ...resp.data }
        }
      } finally {
        unlockRuleStatusAction(record.id)
      }
    },
  })
}

function confirmOffline(record: StandardRuleListItem) {
  if (!canChangeStatus.value) {
    feedback.warning('当前角色无规则状态变更权限', { scope: 'standard-rule-status' })
    return
  }
  if (statusActionLockedRuleIds.value.has(record.id)) {
    feedback.warning('标准规则状态正在变更，请稍候', {
      key: `standard-rule-status-action-${record.id}`,
    })
    return
  }
  lockRuleStatusAction(record.id)
  Modal.confirm({
    title: '下线标准规则',
    content: `确认下线“${record.rule_name}”？`,
    okText: '下线',
    cancelText: '取消',
    onCancel() {
      unlockRuleStatusAction(record.id)
    },
    async onOk() {
      try {
        const resp = await offlineStandardRule(record.id)
        if (resp.code !== 'OK') {
          feedback.error(resp.message, { key: `standard-rule-status-action-${record.id}` })
          return
        }
        feedback.success('标准规则已下线', {
          key: `standard-rule-status-action-${record.id}`,
        })
        patchRuleRow(record.id, resp.data)
        clearRuleDetailCacheById(record.id)
        if (selectedDetail.value?.id === record.id) {
          selectedDetail.value = { ...selectedDetail.value, ...resp.data }
        }
      } finally {
        unlockRuleStatusAction(record.id)
      }
    },
  })
}

function lockRuleStatusAction(ruleId: number) {
  statusActionLockedRuleIds.value = new Set(statusActionLockedRuleIds.value).add(ruleId)
}

function unlockRuleStatusAction(ruleId: number) {
  const next = new Set(statusActionLockedRuleIds.value)
  next.delete(ruleId)
  statusActionLockedRuleIds.value = next
}

function confirmDelete(record: StandardRuleListItem) {
  if (!canDelete.value) {
    feedback.warning('当前角色无规则删除权限', { scope: 'standard-rule-delete' })
    return
  }
  if (record.status === 'active') {
    feedback.warning('生效中的标准规则不可删除，请先下线后再删除', {
      key: 'standard-rule-active-delete-blocked',
    })
    return
  }
  Modal.confirm({
    title: '删除标准规则',
    content: h('div', { class: 'rule-delete-confirm' }, [
      h('div', `确认删除“${record.rule_name}”？`),
      record.status === 'unpublished'
        ? h('div', { class: 'rule-delete-confirm-warning' }, '警告！未发布规则被删除将不可追溯！')
        : null,
    ]),
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      const resp = await deleteStandardRule(record.id)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'standard-rule-delete' })
        return
      }
      feedback.success('标准规则已删除', { scope: 'standard-rule-delete' })
      removeRuleRow(record.id)
      await refreshRuleFilterOptions()
      clearRuleDetailCacheById(record.id)
      if (selectedDetail.value?.id === record.id) {
        selectedDetail.value = null
        detailOpen.value = false
        editOpen.value = false
      }
    },
  })
}

function openImport() {
  if (!canImport.value) {
    feedback.warning('当前角色无批量导入规则权限', { scope: 'standard-rule-import' })
    return
  }
  if (!categoryPaths.value.length) {
    feedback.warning('当前项目暂无已上线三级分类，请先维护场景信息', { scope: 'standard-rule-import' })
    return
  }
  if (!fieldCandidates.value.length) {
    feedback.warning('当前项目暂无数据源字段，请先维护项目信息', { scope: 'standard-rule-import' })
    return
  }
  importOpen.value = true
}

function openAiExpansion() {
  showFeatureUnavailable()
}

function uniqueOptions(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).map((value) => ({ label: value, value }))
}

function uniqueBy<T extends Record<string, unknown>>(values: T[], key: keyof T) {
  const seen = new Set<unknown>()
  return values.filter((item) => {
    const value = item[key]
    if (seen.has(value)) return false
    seen.add(value)
    return true
  })
}

function ensureStatusFilterOption(status: RuleStatus, statusLabel: string) {
  if (filterOptions.value.statuses.some((item) => item.status === status)) return
  filterOptions.value = {
    ...filterOptions.value,
    statuses: [...filterOptions.value.statuses, { status, status_label: statusLabel }],
  }
}

function emptyFilterOptions(): StandardRuleFilterOptions {
  return {
    rule_names: [],
    created_by: [],
    statuses: [],
    category_paths: [],
  }
}

</script>

<template>
  <section class="page-shell scene-page rule-page">
    <RuleFilterPanel
      :total="total"
      :filters="filters"
      :can-create="canCreate"
      :can-import="canImport"
      :rule-name-options="ruleNameOptions"
      :created-by-options="createdByOptions"
      :status-options="statusOptions"
      :level1-options="level1Options"
      :level2-options="level2Options"
      :level3-options="level3Options"
      :area-options="areaOptions"
      @create="openCreate"
      @batch-import="openImport"
      @ai="openAiExpansion"
      @query="loadRows"
      @reset="resetFilters()"
      @level1-change="handleLevel1Change"
      @level2-change="handleLevel2Change"
      @level3-change="handleLevel3Change"
    />

    <RuleCardList
      :rows="rows"
      :loading="loading"
      :empty-text="ruleListEmptyText"
      :total="total"
      :page="page"
      :page-size="pageSize"
      :can-edit="canEdit"
      :can-change-status="canChangeStatus"
      :can-delete="canDelete"
      @detail="openDetail"
      @edit="openEdit"
      @publish="confirmPublish"
      @offline="confirmOffline"
      @delete="confirmDelete"
      @page-change="handlePageChange"
    />

    <RuleFormModal
      v-model:open="createOpen"
      mode="create"
      :project-id="currentProjectId"
      :category-paths="categoryPaths"
      :field-candidates="fieldCandidates"
      @saved="handleRuleSaved"
    />

    <RuleFormModal
      v-model:open="editOpen"
      mode="edit"
      :project-id="selectedDetail?.project_id"
      :category-paths="categoryPaths"
      :field-candidates="fieldCandidates"
      :detail="selectedDetail"
      @saved="handleRuleSaved"
    />

    <RuleDetailModal
      v-model:open="detailOpen"
      :detail="selectedDetail"
      :can-edit="canEdit"
      @edit="openEditFromDetail"
    />

    <RuleImportModal v-model:open="importOpen" :project-id="currentProjectId" @imported="reloadRuleData" />
  </section>
</template>
