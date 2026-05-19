<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { message, Modal } from 'ant-design-vue'
import { PlusOutlined, UploadOutlined } from '@ant-design/icons-vue'
import {
  deleteStandardRule,
  fetchRuleCategoryPaths,
  fetchRuleFieldCandidates,
  fetchStandardRuleDetail,
  fetchStandardRules,
  offlineStandardRule,
  publishStandardRule,
  ruleStatusOptions,
  type RuleCategoryPath,
  type RuleFieldCandidate,
  type RuleStatus,
  type StandardRuleDetail,
  type StandardRuleListItem,
} from '../api/standardRules'
import {
  currentProject,
  currentProjectId,
  hasCurrentProject,
  loadProjectContext,
} from '../session/projectContext'
import { hasButton } from '../session/sessionState'
import RuleDetailModal from './standard-rules/RuleDetailModal.vue'
import RuleFormModal from './standard-rules/RuleFormModal.vue'
import RuleImportModal from './standard-rules/RuleImportModal.vue'

const categoryPaths = ref<RuleCategoryPath[]>([])
const fieldCandidates = ref<RuleFieldCandidate[]>([])
const rows = ref<StandardRuleListItem[]>([])
const filterOptionRows = ref<StandardRuleListItem[]>([])
const total = ref(0)
const loading = ref(false)
const page = ref(1)
const pageSize = ref(10)
const projectContextReady = ref(false)

const filters = reactive<{
  level1Id?: number
  level2Id?: number
  level3Id?: number
  status?: RuleStatus
  createdBy?: string
  keyword?: string
}>({
  level1Id: undefined,
  level2Id: undefined,
  level3Id: undefined,
  status: undefined,
  createdBy: undefined,
  keyword: undefined,
})

const columns = [
  { title: '序号', key: 'row_index', width: 70, className: 'scene-index-column' },
  { title: '规则名称', dataIndex: 'rule_name', key: 'rule_name', width: 180 },
  { title: '规则类型', dataIndex: 'rule_type_label', key: 'rule_type_label', width: 110 },
  { title: '一级分类', dataIndex: 'level_1_name', key: 'level_1_name', width: 130 },
  { title: '二级分类', dataIndex: 'level_2_name', key: 'level_2_name', width: 130 },
  { title: '三级分类', dataIndex: 'level_3_name', key: 'level_3_name', width: 150 },
  { title: '状态', dataIndex: 'status_label', key: 'status', width: 100 },
  { title: '当前版本', dataIndex: 'current_version_label', key: 'current_version_label', width: 100 },
  { title: '规则项数', dataIndex: 'item_count', key: 'item_count', width: 90 },
  { title: '权重合计', dataIndex: 'weight_total', key: 'weight_total', width: 90 },
  { title: '逻辑表达式', dataIndex: 'logic_expression', key: 'logic_expression', width: 280 },
  { title: '创建人', dataIndex: 'created_by', key: 'created_by', width: 120 },
  { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at', width: 150 },
  { title: '操作', key: 'actions', width: 260, fixed: 'right' },
]

const createOpen = ref(false)
const editOpen = ref(false)
const detailOpen = ref(false)
const importOpen = ref(false)
const selectedDetail = ref<StandardRuleDetail | null>(null)

const hasSelectedProject = computed(() => Boolean(currentProjectId.value && hasCurrentProject.value))
const canCreate = computed(() => hasSelectedProject.value && hasButton('button.standard_library.create'))
const canImport = computed(() => hasSelectedProject.value && hasButton('button.standard_library.import'))
const canEdit = computed(() => hasButton('button.standard_library.edit'))
const canChangeStatus = computed(() => hasButton('button.standard_library.status'))
const canDelete = computed(() => hasButton('button.standard_library.delete'))
const tablePagination = computed(() => ({
  current: page.value,
  pageSize: pageSize.value,
  total: total.value,
  showSizeChanger: false,
  onChange(nextPage: number) {
    page.value = nextPage
    void loadRows()
  },
}))
const tableLocale = computed(() => ({
  emptyText: hasSelectedProject.value ? '暂无标准规则' : '请先创建或选择项目',
}))
const level1Options = computed(() =>
  uniqueBy(categoryPaths.value, 'level_1_id').map((item) => ({
    label: item.level_1_name,
    value: item.level_1_id,
  })),
)
const level2Options = computed(() =>
  uniqueBy(
    categoryPaths.value.filter((item) => !filters.level1Id || item.level_1_id === filters.level1Id),
    'level_2_id',
  ).map((item) => ({ label: item.level_2_name, value: item.level_2_id })),
)
const level3Options = computed(() =>
  categoryPaths.value
    .filter((item) => !filters.level2Id || item.level_2_id === filters.level2Id)
    .map((item) => ({ label: item.level_3_name, value: item.level_3_id })),
)
const createdByOptions = computed(() =>
  uniqueOptions(filterOptionRows.value.map((item) => item.created_by)),
)

onMounted(async () => {
  await loadProjectContext()
  await loadProjectDependentOptions()
  await loadRows()
  projectContextReady.value = true
})

watch(currentProjectId, async (nextProjectId, previousProjectId) => {
  if (!projectContextReady.value || nextProjectId === previousProjectId) return
  resetFilters(false)
  await loadProjectDependentOptions()
  await loadRows()
})

async function loadProjectDependentOptions() {
  if (!hasSelectedProject.value) {
    categoryPaths.value = []
    fieldCandidates.value = []
    filterOptionRows.value = []
    return
  }
  categoryPaths.value = await fetchRuleCategoryPaths(currentProjectId.value!)
  fieldCandidates.value = await fetchRuleFieldCandidates(currentProjectId.value!)
  const options = await fetchStandardRules({
    projectId: currentProjectId.value,
    page: 1,
    pageSize: 500,
  })
  filterOptionRows.value = options.items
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
      projectId: currentProjectId.value,
      level1Id: filters.level1Id,
      level2Id: filters.level2Id,
      level3Id: filters.level3Id,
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
  await loadProjectDependentOptions()
  await loadRows()
}

function handleLevel1Change() {
  filters.level2Id = undefined
  filters.level3Id = undefined
}

function handleLevel2Change() {
  filters.level3Id = undefined
}

function resetFilters(reload = true) {
  filters.level1Id = undefined
  filters.level2Id = undefined
  filters.level3Id = undefined
  filters.status = undefined
  filters.createdBy = undefined
  filters.keyword = undefined
  page.value = 1
  if (reload) void loadRows()
}

function openCreate() {
  if (!canCreate.value) {
    message.warning('当前角色无快速创建规则权限')
    return
  }
  if (!categoryPaths.value.length) {
    message.warning('当前项目暂无三级分类，请先维护场景信息')
    return
  }
  if (!fieldCandidates.value.length) {
    message.warning('当前项目暂无数据源字段，请先维护项目信息')
    return
  }
  selectedDetail.value = null
  createOpen.value = true
}

async function openDetail(record: StandardRuleListItem) {
  selectedDetail.value = await fetchStandardRuleDetail(record.id)
  detailOpen.value = true
}

async function openEdit(record: StandardRuleListItem) {
  if (!canEdit.value) {
    message.warning('当前角色无编辑规则权限')
    return
  }
  selectedDetail.value = await fetchStandardRuleDetail(record.id)
  editOpen.value = true
}

function confirmPublish(record: StandardRuleListItem) {
  if (!canChangeStatus.value) {
    message.warning('当前角色无规则状态变更权限')
    return
  }
  const title = record.status === 'offline' ? '重新发布标准规则' : '发布标准规则'
  Modal.confirm({
    title,
    content: `确认${record.status === 'offline' ? '重新发布' : '发布'}“${record.rule_name}”？`,
    okText: '确认',
    cancelText: '取消',
    async onOk() {
      const resp = await publishStandardRule(record.id)
      if (resp.code !== 'OK') return message.error(resp.message)
      message.success(record.status === 'offline' ? '标准规则已重新发布' : '标准规则已发布')
      await reloadRuleData()
    },
  })
}

function confirmOffline(record: StandardRuleListItem) {
  if (!canChangeStatus.value) {
    message.warning('当前角色无规则状态变更权限')
    return
  }
  Modal.confirm({
    title: '下线标准规则',
    content: `确认下线“${record.rule_name}”？`,
    okText: '下线',
    cancelText: '取消',
    async onOk() {
      const resp = await offlineStandardRule(record.id)
      if (resp.code !== 'OK') return message.error(resp.message)
      message.success('标准规则已下线')
      await reloadRuleData()
    },
  })
}

function confirmDelete(record: StandardRuleListItem) {
  if (!canDelete.value) {
    message.warning('当前角色无规则删除权限')
    return
  }
  Modal.confirm({
    title: '删除标准规则',
    content: `确认删除“${record.rule_name}”？未发布规则将硬删除，已下线规则将隐藏保留追溯。`,
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      const resp = await deleteStandardRule(record.id)
      if (resp.code !== 'OK') return message.error(resp.message)
      message.success('标准规则已删除')
      await reloadRuleData()
    },
  })
}

function openImport() {
  if (!canImport.value) {
    message.warning('当前角色无批量导入规则权限')
    return
  }
  importOpen.value = true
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

function formatCell(record: StandardRuleListItem, dataIndex?: string) {
  if (!dataIndex) return '-'
  const value = record[dataIndex as keyof StandardRuleListItem]
  if (value === undefined || value === null || value === '') return '-'
  return String(value)
}

function formatDateTime(value: string) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}
</script>

<template>
  <section class="page-shell scene-page rule-page">
    <div class="scene-filter-panel">
      <div class="scene-list-toolbar">
        <div class="scene-list-title">
          <strong>标准规则列表</strong>
          <span>共 {{ total }} 条标准规则</span>
        </div>
        <a-space>
          <a-button v-if="canImport" @click="openImport">
            <template #icon><UploadOutlined /></template>
            批量导入
          </a-button>
          <a-button v-if="canCreate" type="primary" @click="openCreate">
            <template #icon><PlusOutlined /></template>
            快速创建
          </a-button>
        </a-space>
      </div>

      <div class="rule-filter-band">
        <label class="scene-filter-field">
          <span>一级分类</span>
          <a-select
            v-model:value="filters.level1Id"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择一级分类"
            show-search
            @change="handleLevel1Change"
          >
            <a-select-option v-for="item in level1Options" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>二级分类</span>
          <a-select
            v-model:value="filters.level2Id"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择二级分类"
            show-search
            @change="handleLevel2Change"
          >
            <a-select-option v-for="item in level2Options" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>三级分类</span>
          <a-select
            v-model:value="filters.level3Id"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择三级分类"
            show-search
          >
            <a-select-option v-for="item in level3Options" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>规则状态</span>
          <a-select
            v-model:value="filters.status"
            allow-clear
            class="scene-filter-control"
            placeholder="请选择状态"
          >
            <a-select-option v-for="item in ruleStatusOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>创建人</span>
          <a-select
            v-model:value="filters.createdBy"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择创建人"
            show-search
          >
            <a-select-option v-for="item in createdByOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>关键字</span>
          <a-input v-model:value="filters.keyword" placeholder="规则名称 / 参考数据" />
        </label>
        <a-space class="scene-filter-actions">
          <a-button type="primary" @click="loadRows">查询</a-button>
          <a-button @click="resetFilters()">重置</a-button>
        </a-space>
      </div>
    </div>

    <div class="scene-table-band">
      <a-table
        class="scene-data-table rule-data-table"
        :columns="columns"
        :data-source="rows"
        :loading="loading"
        :locale="tableLocale"
        :pagination="tablePagination"
        :scroll="{ x: 2220 }"
        row-key="id"
        size="middle"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'row_index'">
            <span class="scene-row-index">{{ (page - 1) * pageSize + Number(index ?? 0) + 1 }}</span>
          </template>
          <template v-else-if="column.key === 'rule_name'">
            <a-button class="rule-name-button" type="link" @click="openDetail(record)">
              {{ record.rule_name }}
            </a-button>
          </template>
          <template v-else-if="column.key === 'status'">
            <span :class="`rule-status-badge ${record.status}`">{{ record.status_label }}</span>
          </template>
          <template v-else-if="column.key === 'updated_at'">
            <a-tooltip :title="formatDateTime(record.updated_at)">
              <span class="scene-table-cell-text">{{ formatDateTime(record.updated_at) }}</span>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'actions'">
            <a-space class="scene-action-buttons rule-action-buttons">
              <a-button type="link" size="small" @click="openDetail(record)">详情</a-button>
              <a-button v-if="canEdit" type="link" size="small" @click="openEdit(record)">编辑</a-button>
              <a-button
                v-if="canChangeStatus && record.status !== 'active'"
                type="link"
                size="small"
                @click="confirmPublish(record)"
              >
                {{ record.status === 'offline' ? '重新发布' : '发布' }}
              </a-button>
              <a-button
                v-if="canChangeStatus && record.status === 'active'"
                type="link"
                size="small"
                @click="confirmOffline(record)"
              >
                下线
              </a-button>
              <a-button
                v-if="canDelete && record.status !== 'active'"
                type="link"
                size="small"
                danger
                @click="confirmDelete(record)"
              >
                删除
              </a-button>
            </a-space>
          </template>
          <template v-else>
            <a-tooltip :title="formatCell(record, column.dataIndex)">
              <span class="scene-table-cell-text">{{ formatCell(record, column.dataIndex) }}</span>
            </a-tooltip>
          </template>
        </template>
      </a-table>
    </div>

    <RuleFormModal
      v-model:open="createOpen"
      mode="create"
      :current-project="currentProject"
      :project-id="currentProjectId"
      :category-paths="categoryPaths"
      :field-candidates="fieldCandidates"
      @saved="reloadRuleData"
    />

    <RuleFormModal
      v-model:open="editOpen"
      mode="edit"
      :current-project="currentProject"
      :project-id="selectedDetail?.project_id"
      :category-paths="categoryPaths"
      :field-candidates="fieldCandidates"
      :detail="selectedDetail"
      @saved="reloadRuleData"
    />

    <RuleDetailModal v-model:open="detailOpen" :detail="selectedDetail" />

    <RuleImportModal v-model:open="importOpen" @imported="reloadRuleData" />
  </section>
</template>
