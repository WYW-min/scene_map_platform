<script setup lang="ts">
import { computed, h, onMounted, reactive, ref, watch } from 'vue'
import { Modal } from 'ant-design-vue'
import { PlusOutlined, UploadOutlined } from '@ant-design/icons-vue'
import {
  deleteSceneCategory,
  fetchSceneCategories,
  offlineSceneCategory,
  onlineSceneCategory,
  sceneAreas,
  sceneCategoryStatusOptions,
  type SceneArea,
  type SceneCategoryItem,
  type SceneCategoryStatus,
} from '../api/sceneCategories'
import { hasButton } from '../session/sessionState'
import {
  currentProject,
  currentProjectId,
  loadProjectContext,
  projectOptions,
} from '../session/projectContext'
import ModuleEmptyState from '../components/layout/ModuleEmptyState.vue'
import ModuleListToolbar from '../components/layout/ModuleListToolbar.vue'
import OverflowTooltip from '../components/OverflowTooltip.vue'
import SceneCreateModal from './scene-information/SceneCreateModal.vue'
import SceneEditModal from './scene-information/SceneEditModal.vue'
import SceneImportModal from './scene-information/SceneImportModal.vue'
import { formatBeijingDateTime } from '../utils/dateTime'
import { feedback } from '../utils/feedback'

const rows = ref<SceneCategoryItem[]>([])
const filterOptionRows = ref<SceneCategoryItem[]>([])
const total = ref(0)
const loading = ref(false)
const projectContextReady = ref(false)
const page = ref(1)
const pageSize = ref(10)

const filters = reactive<{
  level1Name?: string
  level2Name?: string
  level3Name?: string
  createdBy?: string
  area?: SceneArea
  status?: SceneCategoryStatus
}>({
  level1Name: undefined,
  level2Name: undefined,
  level3Name: undefined,
  createdBy: undefined,
  area: undefined,
  status: undefined,
})

const columns = [
  { title: '序号', key: 'row_index', width: 70, className: 'scene-index-column' },
  { title: '一级分类', dataIndex: 'level_1_name', key: 'level_1_name', width: 140 },
  { title: '一级分类定义', dataIndex: 'level_1_definition', key: 'level_1_definition', width: 220 },
  { title: '二级分类', dataIndex: 'level_2_name', key: 'level_2_name', width: 140 },
  { title: '二级分类定义', dataIndex: 'level_2_definition', key: 'level_2_definition', width: 220 },
  { title: '三级分类', dataIndex: 'level_3_name', key: 'level_3_name', width: 140 },
  { title: '三级分类定义', dataIndex: 'level_3_definition', key: 'level_3_definition', width: 240 },
  { title: '场景关键词', key: 'keywords', width: 190 },
  { title: '状态', dataIndex: 'status_label', key: 'status', width: 100, className: 'scene-status-column' },
  { title: '备注', dataIndex: 'remark', key: 'remark', width: 240 },
  { title: '场景创建人', dataIndex: 'created_by', key: 'created_by', width: 120 },
  { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 120 },
  { title: '最近编辑人', dataIndex: 'updated_by', key: 'updated_by', width: 120 },
  { title: '最近编辑时间', dataIndex: 'updated_at', key: 'updated_at', width: 150 },
  { title: '作用区域', dataIndex: 'area', key: 'area', width: 110 },
  { title: '操作', key: 'actions', width: 170, fixed: 'right', className: 'scene-actions-column' },
]

const createOpen = ref(false)
const editOpen = ref(false)
const editContext = ref<SceneCategoryItem | null>(null)
const importOpen = ref(false)

const hasSelectedProject = computed(() => Boolean(currentProjectId.value && currentProject.value))
const editProject = computed(() =>
  editContext.value
    ? projectOptions.value.find((project) => project.id === editContext.value?.project_id)
    : undefined,
)
const tablePagination = computed(() => ({
  current: page.value,
  pageSize: pageSize.value,
  showSizeChanger: false,
  total: total.value,
}))
const tableLocale = computed(() => ({
  emptyText: h(ModuleEmptyState, {
    compact: true,
    description: hasSelectedProject.value ? '暂无场景分类' : '请先创建或选择项目',
  }),
}))
const level1FilterOptions = computed(() =>
  uniqueOptions(filterOptionRows.value.map((row) => row.level_1_name)),
)
const level2FilterOptions = computed(() =>
  uniqueOptions(filterOptionRows.value.map((row) => row.level_2_name)),
)
const level3FilterOptions = computed(() =>
  uniqueOptions(filterOptionRows.value.map((row) => row.level_3_name)),
)
const createdByFilterOptions = computed(() =>
  uniqueOptions(filterOptionRows.value.map((row) => row.created_by)),
)
const canCreateScene = computed(() => hasSelectedProject.value && hasButton('button.information.scene.create'))
const canImportScene = computed(() => hasSelectedProject.value && hasButton('button.information.scene.import'))
const canEditScene = computed(() => hasButton('button.information.scene.edit'))
const canChangeSceneStatus = computed(() => hasButton('button.information.scene.status'))
const canDeleteScene = computed(() => hasButton('button.information.scene.delete'))

onMounted(async () => {
  await loadProjectContext()
  await loadFilterOptionRows()
  await loadRows()
  projectContextReady.value = true
})

watch(currentProjectId, async (nextProjectId, previousProjectId) => {
  if (!projectContextReady.value || nextProjectId === previousProjectId) return
  resetFilterState()
  await loadFilterOptionRows()
  await loadRows()
})

async function loadRows() {
  if (!hasSelectedProject.value) {
    rows.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await fetchSceneCategories({
      projectId: currentProjectId.value,
      level1Name: filters.level1Name?.trim() || undefined,
      level2Name: filters.level2Name?.trim() || undefined,
      level3Name: filters.level3Name?.trim() || undefined,
      createdBy: filters.createdBy?.trim() || undefined,
      area: filters.area,
      status: filters.status,
      page: page.value,
      pageSize: pageSize.value,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadFilterOptionRows() {
  if (!hasSelectedProject.value) {
    filterOptionRows.value = []
    return
  }
  const data = await fetchSceneCategories({ projectId: currentProjectId.value, page: 1, pageSize: 200 })
  filterOptionRows.value = data.items
}

function resetFilterState() {
  filters.level1Name = undefined
  filters.level2Name = undefined
  filters.level3Name = undefined
  filters.createdBy = undefined
  filters.area = undefined
  filters.status = undefined
}

function resetFilters() {
  resetFilterState()
  page.value = 1
  void loadRows()
}

function searchRows() {
  page.value = 1
  void loadRows()
}

function handlePageChange(nextPage: number, nextPageSize: number) {
  page.value = nextPage
  pageSize.value = nextPageSize
  void loadRows()
}

function openCreate() {
  if (!canCreateScene.value) {
    feedback.warning('当前角色无新增场景分类权限', { scope: 'scene-create-permission' })
    return
  }
  createOpen.value = true
}

function openEdit(record: SceneCategoryItem) {
  if (!canEditScene.value) {
    feedback.warning('当前角色无编辑场景分类权限', { scope: 'scene-edit-permission' })
    return
  }
  editContext.value = record
  editOpen.value = true
}

async function reloadSceneData() {
  await loadFilterOptionRows()
  await loadRows()
}

function confirmDelete(record: SceneCategoryItem) {
  if (!canDeleteScene.value) {
    feedback.warning('当前角色无删除场景分类权限', { scope: 'scene-delete-permission' })
    return
  }
  Modal.confirm({
    title: '删除三级分类',
    content: `确认删除“${record.level_1_name} / ${record.level_2_name} / ${record.level_3_name}”？`,
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      const resp = await deleteSceneCategory(record.level_3_id)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-delete' })
        return
      }
      feedback.success('三级分类已删除', { scope: 'scene-delete' })
      await reloadSceneData()
    },
  })
}

function confirmOnline(record: SceneCategoryItem) {
  if (!canChangeSceneStatus.value) {
    feedback.warning('当前角色无场景信息上线/下线权限', { scope: 'scene-status-permission' })
    return
  }
  Modal.confirm({
    title: '上线场景信息',
    content: `确认上线“${record.level_1_name} / ${record.level_2_name} / ${record.level_3_name}”？`,
    okText: '上线',
    cancelText: '取消',
    async onOk() {
      const resp = await onlineSceneCategory(record.level_3_id)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-status' })
        return
      }
      feedback.success('场景信息已上线', { scope: 'scene-status' })
      await reloadSceneData()
    },
  })
}

function confirmOffline(record: SceneCategoryItem) {
  if (!canChangeSceneStatus.value) {
    feedback.warning('当前角色无场景信息上线/下线权限', { scope: 'scene-status-permission' })
    return
  }
  Modal.confirm({
    title: '下线场景信息',
    content: `确认下线“${record.level_1_name} / ${record.level_2_name} / ${record.level_3_name}”？`,
    okText: '下线',
    cancelText: '取消',
    async onOk() {
      const resp = await offlineSceneCategory(record.level_3_id)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'scene-status' })
        return
      }
      feedback.success('场景信息已下线', { scope: 'scene-status' })
      await reloadSceneData()
    },
  })
}

function openImport() {
  if (!canImportScene.value) {
    feedback.warning('当前角色无批量导入权限', { scope: 'scene-import-permission' })
    return
  }
  importOpen.value = true
}

function uniqueOptions(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).map((value) => ({ label: value, value }))
}

function filterSelectOption(input: string, option?: { value?: string; label?: string; children?: string }) {
  const keyword = input.trim().toLowerCase()
  if (!keyword) return true
  return String(option?.label ?? option?.children ?? option?.value ?? '')
    .toLowerCase()
    .includes(keyword)
}

function formatCell(record: SceneCategoryItem, dataIndex?: string) {
  if (!dataIndex) return '-'
  const value = record[dataIndex as keyof SceneCategoryItem]
  if (value === undefined || value === null || value === '') return '-'
  if (Array.isArray(value)) return value.join('、') || '-'
  return String(value)
}

function rowIndex(index: number) {
  return (page.value - 1) * pageSize.value + index + 1
}

function formatDateTime(value: string) {
  return formatBeijingDateTime(value)
}
</script>

<template>
  <section class="page-shell scene-page">
    <div class="scene-filter-panel">
      <ModuleListToolbar title="场景分类列表" :summary="`共 ${total} 条三级分类`">
        <template #actions>
          <a-space>
            <a-button v-if="canImportScene" @click="openImport">
              <template #icon><UploadOutlined /></template>
              批量导入
            </a-button>
            <a-button v-if="canCreateScene" type="primary" @click="openCreate">
              <template #icon><PlusOutlined /></template>
              快速创建
            </a-button>
          </a-space>
        </template>
      </ModuleListToolbar>

      <div class="scene-filter-band scene-category-filter-band">
        <label class="scene-filter-field">
          <span>一级分类</span>
          <a-select
            v-model:value="filters.level1Name"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择一级分类"
            show-search
            :filter-option="filterSelectOption"
          >
            <a-select-option
              v-for="item in level1FilterOptions"
              :key="item.value"
              :value="item.value"
              :label="item.label"
            >
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>二级分类</span>
          <a-select
            v-model:value="filters.level2Name"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择二级分类"
            show-search
            :filter-option="filterSelectOption"
          >
            <a-select-option
              v-for="item in level2FilterOptions"
              :key="item.value"
              :value="item.value"
              :label="item.label"
            >
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>三级分类</span>
          <a-select
            v-model:value="filters.level3Name"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择三级分类"
            show-search
            :filter-option="filterSelectOption"
          >
            <a-select-option
              v-for="item in level3FilterOptions"
              :key="item.value"
              :value="item.value"
              :label="item.label"
            >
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
            :filter-option="filterSelectOption"
          >
            <a-select-option
              v-for="item in createdByFilterOptions"
              :key="item.value"
              :value="item.value"
              :label="item.label"
            >
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field">
          <span>作用区域</span>
          <a-select
            v-model:value="filters.area"
            allow-clear
            class="scene-filter-control"
            placeholder="请选择作用区域"
          >
            <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
              {{ area }}
            </a-select-option>
          </a-select>
        </label>
        <label class="scene-filter-field scene-status-filter-field">
          <span>状态</span>
          <a-select
            v-model:value="filters.status"
            allow-clear
            class="scene-filter-control"
            placeholder="请选择状态"
          >
            <a-select-option
              v-for="item in sceneCategoryStatusOptions"
              :key="item.value"
              :value="item.value"
            >
              {{ item.label }}
            </a-select-option>
          </a-select>
        </label>
        <a-space class="scene-filter-actions">
          <a-button type="primary" @click="searchRows">查询</a-button>
          <a-button @click="resetFilters">重置</a-button>
        </a-space>
      </div>
    </div>

    <div class="scene-table-band">
      <a-table
        class="scene-data-table"
        :columns="columns"
        :data-source="rows"
        :loading="loading"
        :locale="tableLocale"
        :pagination="false"
        :scroll="{ x: 2520 }"
        row-key="level_3_id"
        size="middle"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'row_index'">
            <span class="scene-row-index">{{ rowIndex(Number(index ?? 0)) }}</span>
          </template>
          <template v-else-if="column.key === 'keywords'">
            <OverflowTooltip
              :content="record.keywords.join('、') || '-'"
              text-class="scene-keyword-text"
            />
          </template>
          <template v-else-if="column.key === 'created_at' || column.key === 'updated_at'">
            <span class="scene-table-cell-text">
              {{ formatDateTime(formatCell(record, column.dataIndex)) }}
            </span>
          </template>
          <template v-else-if="column.key === 'status'">
            <a-tag :class="`scene-status-tag scene-status-${record.status}`">
              {{ record.status_label }}
            </a-tag>
          </template>
          <template v-else-if="column.key === 'actions'">
            <a-space
              v-if="canEditScene || canChangeSceneStatus || canDeleteScene"
              class="scene-action-buttons"
            >
              <a-button v-if="canEditScene" type="link" size="small" @click="openEdit(record)">
                编辑
              </a-button>
              <a-button
                v-if="canChangeSceneStatus && record.status === 'draft'"
                type="link"
                size="small"
                @click="confirmOnline(record)"
              >
                上线
              </a-button>
              <a-button
                v-if="canChangeSceneStatus && record.status === 'official'"
                type="link"
                size="small"
                @click="confirmOffline(record)"
              >
                下线
              </a-button>
              <a-button
                v-if="canDeleteScene"
                type="link"
                size="small"
                danger
                @click="confirmDelete(record)"
              >
                删除
              </a-button>
            </a-space>
            <span v-else>-</span>
          </template>
          <template v-else>
            <OverflowTooltip
              :content="formatCell(record, column.dataIndex)"
              text-class="scene-table-cell-text"
            />
          </template>
        </template>
      </a-table>
      <div class="pagination-wrapper">
        <span>共 {{ total }} 条</span>
        <a-pagination
          :current="tablePagination.current"
          :page-size="tablePagination.pageSize"
          :show-size-changer="false"
          :total="tablePagination.total"
          @change="handlePageChange"
        />
      </div>
    </div>

    <SceneCreateModal
      v-model:open="createOpen"
      :project-id="currentProjectId"
      :project-name="currentProject?.name"
      :project-code="currentProject?.project_code"
      @created="reloadSceneData"
    />

    <SceneEditModal
      v-model:open="editOpen"
      :record="editContext"
      :project="editProject"
      @updated="reloadSceneData"
    />

    <SceneImportModal v-model:open="importOpen" :project-id="currentProjectId" @imported="reloadSceneData" />
  </section>
</template>
