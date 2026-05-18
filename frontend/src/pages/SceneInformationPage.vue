<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { message, Modal } from 'ant-design-vue'
import { PlusOutlined, UploadOutlined } from '@ant-design/icons-vue'
import {
  deleteSceneCategory,
  fetchProjectOptions,
  fetchSceneCategories,
  sceneAreas,
  type ProjectOption,
  type SceneArea,
  type SceneCategoryItem,
} from '../api/sceneCategories'
import { hasButton } from '../session/sessionState'
import SceneCreateModal from './scene-information/SceneCreateModal.vue'
import SceneEditModal from './scene-information/SceneEditModal.vue'
import SceneImportModal from './scene-information/SceneImportModal.vue'

const projects = ref<ProjectOption[]>([])
const rows = ref<SceneCategoryItem[]>([])
const filterOptionRows = ref<SceneCategoryItem[]>([])
const total = ref(0)
const loading = ref(false)

const filters = reactive<{
  projectId?: number
  level1Name?: string
  level2Name?: string
  level3Name?: string
  createdBy?: string
  area?: SceneArea
}>({
  projectId: undefined,
  level1Name: undefined,
  level2Name: undefined,
  level3Name: undefined,
  createdBy: undefined,
  area: undefined,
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
  { title: '备注', dataIndex: 'remark', key: 'remark', width: 240 },
  { title: '场景创建人', dataIndex: 'created_by', key: 'created_by', width: 120 },
  { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 120 },
  { title: '最近编辑人', dataIndex: 'updated_by', key: 'updated_by', width: 120 },
  { title: '最近编辑时间', dataIndex: 'updated_at', key: 'updated_at', width: 150 },
  { title: '作用区域', dataIndex: 'area', key: 'area', width: 110 },
  { title: '操作', key: 'actions', width: 120, fixed: 'right' },
]

const createOpen = ref(false)
const editOpen = ref(false)
const editContext = ref<SceneCategoryItem | null>(null)
const importOpen = ref(false)

const currentProject = computed(() =>
  projects.value.find((project) => project.id === filters.projectId),
)
const hasSelectedProject = computed(() => Boolean(filters.projectId && currentProject.value))
const editProject = computed(() =>
  editContext.value
    ? projects.value.find((project) => project.id === editContext.value?.project_id)
    : undefined,
)
const tablePagination = computed(() => ({
  pageSize: 10,
  showSizeChanger: false,
  total: total.value,
  // showTotal: (count: number) => `${count} 条三级分类`,
}))
const tableLocale = computed(() => ({
  emptyText: hasSelectedProject.value ? '暂无场景分类' : '请先创建或选择项目',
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
const canDeleteScene = computed(() => hasButton('button.information.scene.delete'))

onMounted(async () => {
  await loadProjects()
  await loadFilterOptionRows()
  await loadRows()
})

async function loadProjects() {
  projects.value = await fetchProjectOptions()
  if (!filters.projectId && projects.value.length > 0) {
    filters.projectId = projects.value[0].id
  }
}

async function loadRows() {
  if (!hasSelectedProject.value) {
    rows.value = []
    total.value = 0
    return
  }
  loading.value = true
  try {
    const data = await fetchSceneCategories({
      projectId: filters.projectId,
      level1Name: filters.level1Name?.trim() || undefined,
      level2Name: filters.level2Name?.trim() || undefined,
      level3Name: filters.level3Name?.trim() || undefined,
      createdBy: filters.createdBy?.trim() || undefined,
      area: filters.area,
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
  const data = await fetchSceneCategories({ projectId: filters.projectId })
  filterOptionRows.value = data.items
}

function resetFilters() {
  filters.level1Name = undefined
  filters.level2Name = undefined
  filters.level3Name = undefined
  filters.createdBy = undefined
  filters.area = undefined
  void loadRows()
}

function handleProjectChange() {
  filters.level1Name = undefined
  filters.level2Name = undefined
  filters.level3Name = undefined
  filters.createdBy = undefined
  filters.area = undefined
  void (async () => {
    await loadFilterOptionRows()
    await loadRows()
  })()
}

function openCreate() {
  if (!canCreateScene.value) {
    message.warning('当前角色无新增场景分类权限')
    return
  }
  createOpen.value = true
}

function openEdit(record: SceneCategoryItem) {
  if (!canEditScene.value) {
    message.warning('当前角色无编辑场景分类权限')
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
    message.warning('当前角色无删除场景分类权限')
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
        message.error(resp.message)
        return
      }
      message.success('三级分类已删除')
      await reloadSceneData()
    },
  })
}

function openImport() {
  if (!canImportScene.value) {
    message.warning('当前角色无批量导入权限')
    return
  }
  importOpen.value = true
}

function uniqueOptions(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).map((value) => ({ label: value, value }))
}

function formatCell(record: SceneCategoryItem, dataIndex?: string) {
  if (!dataIndex) return '-'
  const value = record[dataIndex as keyof SceneCategoryItem]
  if (value === undefined || value === null || value === '') return '-'
  if (Array.isArray(value)) return value.join('、') || '-'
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
  <section class="page-shell scene-page">
    <div class="scene-current-project">
      <span class="scene-current-label">当前项目</span>
      <a-select
        v-model:value="filters.projectId"
        class="scene-project-select"
        option-filter-prop="children"
        placeholder="请选择项目"
        show-search
        @change="handleProjectChange"
      >
        <a-select-option v-for="project in projects" :key="project.id" :value="project.id">
          <span class="scene-project-option">
            <span>{{ project.name }}</span>
            <em v-if="project.project_code">（{{ project.project_code }}）</em>
          </span>
        </a-select-option>
      </a-select>
      <span class="scene-current-hint">
        {{ currentProject ? `负责人：${currentProject.owner_name}` : '请先创建或选择项目后维护场景分类' }}
      </span>
    </div>

    <div class="scene-filter-panel">
      <div class="scene-list-toolbar">
        <div class="scene-list-title">
          <strong>场景分类列表</strong>
          <span>共 {{ total }} 条三级分类</span>
        </div>
        <a-space>
          <a-button v-if="canImportScene" @click="openImport">
            <template #icon><UploadOutlined /></template>
            批量导入
          </a-button>
          <a-button v-if="canCreateScene" type="primary" @click="openCreate">
            <template #icon><PlusOutlined /></template>
            新增场景分类
          </a-button>
        </a-space>
      </div>

      <div class="scene-filter-band">
        <label class="scene-filter-field">
          <span>一级分类</span>
          <a-select
            v-model:value="filters.level1Name"
            allow-clear
            class="scene-filter-control"
            option-filter-prop="children"
            placeholder="请选择一级分类"
            show-search
          >
            <a-select-option v-for="item in level1FilterOptions" :key="item.value" :value="item.value">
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
          >
            <a-select-option v-for="item in level2FilterOptions" :key="item.value" :value="item.value">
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
          >
            <a-select-option v-for="item in level3FilterOptions" :key="item.value" :value="item.value">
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
            <a-select-option
              v-for="item in createdByFilterOptions"
              :key="item.value"
              :value="item.value"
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
        <a-space class="scene-filter-actions">
          <a-button type="primary" @click="loadRows">查询</a-button>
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
        :pagination="tablePagination"
        :scroll="{ x: 2380 }"
        row-key="level_3_id"
        size="middle"
      >
        <template #bodyCell="{ column, record, index }">
          <template v-if="column.key === 'row_index'">
            <span class="scene-row-index">{{ Number(index ?? 0) + 1 }}</span>
          </template>
          <template v-else-if="column.key === 'keywords'">
            <a-tooltip :title="record.keywords.join('、') || '-'">
              <span class="scene-keyword-text">{{ record.keywords.join('、') || '-' }}</span>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'created_at' || column.key === 'updated_at'">
            <a-tooltip :title="formatDateTime(formatCell(record, column.dataIndex))">
              <span class="scene-table-cell-text">
                {{ formatDateTime(formatCell(record, column.dataIndex)) }}
              </span>
            </a-tooltip>
          </template>
          <template v-else-if="column.key === 'actions'">
            <a-space v-if="canEditScene || canDeleteScene" class="scene-action-buttons">
              <a-button v-if="canEditScene" type="link" size="small" @click="openEdit(record)">
                编辑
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
            <a-tooltip :title="formatCell(record, column.dataIndex)">
              <span class="scene-table-cell-text">{{ formatCell(record, column.dataIndex) }}</span>
            </a-tooltip>
          </template>
        </template>
      </a-table>
    </div>

    <SceneCreateModal
      v-model:open="createOpen"
      :current-project="currentProject"
      :project-id="filters.projectId"
      @created="reloadSceneData"
    />

    <SceneEditModal
      v-model:open="editOpen"
      :record="editContext"
      :project="editProject"
      @updated="reloadSceneData"
    />

    <SceneImportModal v-model:open="importOpen" @imported="reloadSceneData" />
  </section>
</template>
