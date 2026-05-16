<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import { message, Modal } from 'ant-design-vue'
import {
  DeleteOutlined,
  EditOutlined,
  HolderOutlined,
  PlusOutlined,
} from '@ant-design/icons-vue'
import {
  createProject,
  deleteProject,
  disableProject,
  enableProject,
  fetchDataSourceFields,
  fetchDataSources,
  fetchProjectDetail,
  fetchProjectDataSourceFields,
  fetchProjectOwners,
  fetchProjects,
  updateProject,
  type AnnotationResultOptionPayload,
  type ApplicationUserOption,
  type DataSourceField,
  type DataSourceOption,
  type ProjectDetail,
  type ProjectDisplayField,
  type ProjectListItem,
  type ProjectSavePayload,
} from '../api/projects'
import { hasButton } from '../session/sessionState'

type EditableDisplayField = DataSourceField & {
  checked: boolean
  display_alias: string
}

type EditableAnnotationRow = {
  row_id: number
  source_field_name?: string
  item_alias: string
}

type EditableResultRow = {
  row_id: number
  result_name: string
  result_code?: string
}

const rows = ref<ProjectListItem[]>([])
const filterOptionRows = ref<ProjectListItem[]>([])
const total = ref(0)
const loading = ref(false)
const dataSources = ref<DataSourceOption[]>([])
const sourceFields = ref<DataSourceField[]>([])
const fieldsLoading = ref(false)
const projectOwners = ref<ApplicationUserOption[]>([])
const ownersLoading = ref(false)

const filters = reactive<{
  projectName?: string
  ownerName?: string
  createdBy?: string
  status?: 'enabled' | 'disabled'
}>({
  projectName: undefined,
  ownerName: undefined,
  createdBy: undefined,
  status: undefined,
})

const pagination = reactive({
  current: 1,
  pageSize: 12,
})

const projectModalOpen = ref(false)
const projectModalMode = ref<'create' | 'edit'>('create')
const projectSubmitting = ref(false)
const editingProjectId = ref<number | null>(null)
const rowSeed = ref(20)
const draggedDisplayFieldName = ref<string | null>(null)
const displayFieldDropTargetName = ref<string | null>(null)

const projectForm = reactive({
  projectName: '',
  ownerId: '',
  ownerName: '',
  dateRange: null as [Dayjs, Dayjs] | null,
  description: '',
  sourceType: 'clickhouse',
  sourceName: '',
  sourceTable: undefined as string | undefined,
  sourceDescription: '',
  displayFieldRows: [] as EditableDisplayField[],
  annotationRows: [] as EditableAnnotationRow[],
  resultRows: [] as EditableResultRow[],
})

const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref<ProjectDetail | null>(null)

const dataSourceSelectOptions = computed(() =>
  dataSources.value.map((item) => ({
    label: item.source_name,
    value: item.source_table,
  })),
)

const projectNameOptions = computed(() => {
  const names = [...new Set(filterOptionRows.value.map((item) => item.project_name).filter(Boolean))]
  return names.map((item) => ({ label: item, value: item }))
})

const ownerNameOptions = computed(() => {
  const names = [...new Set(rows.value.map((item) => item.owner_name).filter(Boolean))]
  return names.map((item) => ({ label: item, value: item }))
})

const ownerSelectOptions = computed(() => {
  const options = projectOwners.value.map((item) => ({
    label: ownerOptionLabel(item),
    value: item.external_uid,
  }))
  const currentOwnerId = projectForm.ownerId.trim()
  if (currentOwnerId && !options.some((item) => item.value === currentOwnerId)) {
    options.push({
      label: projectForm.ownerName.trim() || currentOwnerId,
      value: currentOwnerId,
    })
  }
  return options
})

const createdByOptions = computed(() => {
  const names = [...new Set(filterOptionRows.value.map((item) => item.created_by).filter(Boolean))]
  return names.map((item) => ({ label: item, value: item }))
})

const fieldSelectOptions = computed(() =>
  sourceFields.value.map((item) => ({
    label:
      item.default_label && item.default_label !== item.source_field_name
        ? `${item.source_field_name}（${item.default_label}）`
        : item.source_field_name,
    value: item.source_field_name,
  })),
)

const totalText = computed(() => `共 ${total.value} 条`)
const canCreateProject = computed(() => hasButton('button.information.project.create'))
const canEditProject = computed(() => hasButton('button.information.project.edit'))
const canChangeProjectStatus = computed(() => hasButton('button.information.project.status'))
const canDeleteProject = computed(() => hasButton('button.information.project.delete'))

onMounted(async () => {
  const tasks = [loadRows(), loadFilterOptions(), loadProjectOwners()]
  if (canCreateProject.value || canEditProject.value) {
    tasks.push(loadDataSources())
  }
  await Promise.all(tasks)
})

async function loadDataSources() {
  dataSources.value = await fetchDataSources()
}

async function loadProjectOwners() {
  ownersLoading.value = true
  try {
    projectOwners.value = await fetchProjectOwners()
  } finally {
    ownersLoading.value = false
  }
}

async function loadRows() {
  loading.value = true
  try {
    const data = await fetchProjects({
      projectName: filters.projectName,
      ownerName: filters.ownerName,
      createdBy: filters.createdBy,
      status: filters.status,
      page: pagination.current,
      pageSize: pagination.pageSize,
    })
    rows.value = data.items
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadFilterOptions() {
  const data = await fetchProjects({
    page: 1,
    pageSize: 200,
  })
  filterOptionRows.value = data.items
}

function searchProjects() {
  pagination.current = 1
  void loadRows()
}

function resetFilters() {
  filters.projectName = undefined
  filters.ownerName = undefined
  filters.createdBy = undefined
  filters.status = undefined
  pagination.current = 1
  void loadRows()
}

function handlePageChange(page: number, pageSize: number) {
  pagination.current = page
  pagination.pageSize = pageSize
  void loadRows()
}

function resetProjectForm() {
  editingProjectId.value = null
  sourceFields.value = []
  Object.assign(projectForm, {
    projectName: '',
    ownerId: '',
    ownerName: '',
    dateRange: null,
    description: '',
    sourceType: 'clickhouse',
    sourceName: '',
    sourceTable: undefined,
    sourceDescription: '',
    displayFieldRows: [],
    annotationRows: [{ row_id: nextRowId(), source_field_name: undefined, item_alias: '' }],
    resultRows: [{ row_id: nextRowId(), result_name: '', result_code: undefined }],
  })
}

async function openCreateProject() {
  if (!canCreateProject.value) {
    message.warning('当前角色无新增项目权限')
    return
  }
  projectModalMode.value = 'create'
  resetProjectForm()
  if (dataSources.value.length === 0) {
    await loadDataSources()
  }
  if (projectOwners.value.length === 0) {
    await loadProjectOwners()
  }
  projectModalOpen.value = true
}

async function openEditProject(record: ProjectListItem) {
  if (!canEditProject.value) {
    message.warning('当前角色无编辑项目权限')
    return
  }
  projectModalMode.value = 'edit'
  projectSubmitting.value = true
  try {
    if (projectOwners.value.length === 0) {
      await loadProjectOwners()
    }
    const item = await fetchProjectDetail(record.id)
    resetProjectForm()
    editingProjectId.value = item.id
    Object.assign(projectForm, {
      projectName: item.project_name,
      ownerId: item.owner_id || item.owner_name,
      ownerName: item.owner_name,
      dateRange: [dayjs(item.start_date), dayjs(item.end_date)],
      description: item.description,
      sourceType: item.data_source.source_type,
      sourceName: item.data_source.source_name,
      sourceTable: item.data_source.source_table,
      sourceDescription: item.data_source.description,
      annotationRows: item.annotation_items.map((row) => ({
        row_id: nextRowId(),
        source_field_name: row.source_field_name,
        item_alias: row.item_alias,
      })),
      resultRows: item.result_options.map((row) => ({
        row_id: nextRowId(),
        result_name: row.result_name,
        result_code: row.result_code,
      })),
    })
    await loadFieldsForSource(
      item.data_source.source_table,
      item.display_fields,
      () => fetchProjectDataSourceFields(item.id),
    )
    projectModalOpen.value = true
  } finally {
    projectSubmitting.value = false
  }
}

async function viewProject(record: ProjectListItem) {
  detailOpen.value = true
  detailLoading.value = true
  try {
    detail.value = await fetchProjectDetail(record.id)
  } finally {
    detailLoading.value = false
  }
}

async function handleSourceChange(sourceTable: string | undefined) {
  const source = dataSources.value.find((item) => item.source_table === sourceTable)
  projectForm.sourceType = source?.source_type ?? 'clickhouse'
  projectForm.sourceName = source?.source_name ?? ''
  projectForm.sourceTable = sourceTable
  projectForm.sourceDescription = source?.description ?? ''
  projectForm.annotationRows = [{ row_id: nextRowId(), source_field_name: undefined, item_alias: '' }]
  await loadFieldsForSource(sourceTable)
}

function handleOwnerChange(ownerId: string | undefined) {
  projectForm.ownerId = ownerId ?? ''
  if (!ownerId) {
    projectForm.ownerName = ''
    return
  }
  const owner = projectOwners.value.find((item) => item.external_uid === ownerId)
  if (owner) {
    projectForm.ownerName = owner.display_name
  }
}

async function loadFieldsForSource(
  sourceTable: string | undefined,
  selectedRows: ProjectDisplayField[] = [],
  loadFields: (sourceTable: string) => Promise<DataSourceField[]> = fetchDataSourceFields,
) {
  sourceFields.value = []
  projectForm.displayFieldRows = []
  if (!sourceTable) return
  fieldsLoading.value = true
  try {
    sourceFields.value = await loadFields(sourceTable)
    const selectedMap = new Map(selectedRows.map((item) => [item.source_field_name, item]))
    const nextRows = sourceFields.value.map((item) => {
      const selected = selectedMap.get(item.source_field_name)
      return {
        ...item,
        checked: Boolean(selected),
        display_alias: selected?.display_alias ?? item.default_label,
      }
    })
    if (selectedRows.length === 0) {
      projectForm.displayFieldRows = nextRows
      return
    }
    const rowByName = new Map(nextRows.map((item) => [item.source_field_name, item]))
    const selectedOrderedRows = selectedRows
      .map((item) => rowByName.get(item.source_field_name))
      .filter((item): item is EditableDisplayField => Boolean(item))
    const selectedNames = new Set(selectedOrderedRows.map((item) => item.source_field_name))
    const unselectedRows = nextRows.filter((item) => !selectedNames.has(item.source_field_name))
    projectForm.displayFieldRows = [...selectedOrderedRows, ...unselectedRows]
  } finally {
    fieldsLoading.value = false
  }
}

function handleDisplayFieldDragStart(event: DragEvent, field: EditableDisplayField) {
  if (!field.checked) {
    event.preventDefault()
    return
  }
  draggedDisplayFieldName.value = field.source_field_name
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', field.source_field_name)
  }
}

function handleDisplayFieldDragOver(event: DragEvent, field: EditableDisplayField) {
  const sourceName = draggedDisplayFieldName.value || event.dataTransfer?.getData('text/plain')
  if (!sourceName || sourceName === field.source_field_name) return
  event.preventDefault()
  displayFieldDropTargetName.value = field.source_field_name
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
}

function handleDisplayFieldDragLeave(field: EditableDisplayField) {
  if (displayFieldDropTargetName.value === field.source_field_name) {
    displayFieldDropTargetName.value = null
  }
}

function handleDisplayFieldDrop(event: DragEvent, field: EditableDisplayField) {
  event.preventDefault()
  const sourceName = draggedDisplayFieldName.value || event.dataTransfer?.getData('text/plain')
  moveDisplayField(sourceName, field.source_field_name)
  clearDisplayFieldDragState()
}

function handleDisplayFieldDragEnd() {
  clearDisplayFieldDragState()
}

function clearDisplayFieldDragState() {
  draggedDisplayFieldName.value = null
  displayFieldDropTargetName.value = null
}

function moveDisplayField(sourceName: string | null | undefined, targetName: string) {
  if (!sourceName || sourceName === targetName) return
  const rows = projectForm.displayFieldRows
  const sourceIndex = rows.findIndex((item) => item.source_field_name === sourceName)
  const targetIndex = rows.findIndex((item) => item.source_field_name === targetName)
  if (sourceIndex < 0 || targetIndex < 0) return
  const [moved] = rows.splice(sourceIndex, 1)
  rows.splice(targetIndex, 0, moved)
}

function addAnnotationRow() {
  projectForm.annotationRows.push({
    row_id: nextRowId(),
    source_field_name: undefined,
    item_alias: '',
  })
}

function removeAnnotationRow(rowId: number) {
  if (projectForm.annotationRows.length <= 1) return
  projectForm.annotationRows = projectForm.annotationRows.filter((item) => item.row_id !== rowId)
}

function addResultRow() {
  projectForm.resultRows.push({
    row_id: nextRowId(),
    result_name: '',
    result_code: undefined,
  })
}

function removeResultRow(rowId: number) {
  if (projectForm.resultRows.length <= 1) return
  projectForm.resultRows = projectForm.resultRows.filter((item) => item.row_id !== rowId)
}

async function submitProject() {
  const payload = buildSavePayload()
  if (!payload) return
  projectSubmitting.value = true
  try {
    const resp =
      projectModalMode.value === 'create'
        ? await createProject(payload)
        : await updateProject(editingProjectId.value as number, payload)
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    message.success(projectModalMode.value === 'create' ? '项目信息已新增' : '项目信息已更新')
    projectModalOpen.value = false
    await Promise.all([loadRows(), loadFilterOptions()])
  } finally {
    projectSubmitting.value = false
  }
}

function buildSavePayload(): ProjectSavePayload | null {
  const projectName = projectForm.projectName.trim()
  const selectedOwner = projectOwners.value.find((item) => item.external_uid === projectForm.ownerId)
  const ownerId = (selectedOwner?.external_uid ?? projectForm.ownerId).trim()
  const ownerName = (selectedOwner?.display_name ?? projectForm.ownerName).trim()
  if (!projectName) {
    message.warning('请输入项目名称')
    return null
  }
  if (!ownerName) {
    message.warning('请输入项目负责人')
    return null
  }
  if (!projectForm.dateRange?.[0] || !projectForm.dateRange?.[1]) {
    message.warning('请选择项目时间范围')
    return null
  }
  if (!projectForm.sourceTable) {
    message.warning('请选择依赖数据源')
    return null
  }
  const displayFields = projectForm.displayFieldRows.filter((item) => item.checked)
  if (displayFields.length === 0) {
    message.warning('请至少勾选一个任务列表展示字段')
    return null
  }
  const annotationRows = projectForm.annotationRows.filter((item) => item.source_field_name)
  if (annotationRows.length === 0) {
    message.warning('请至少配置一个标注项')
    return null
  }
  if (hasDuplicates(annotationRows.map((item) => item.source_field_name as string))) {
    message.warning('标注项不能选择重复字段')
    return null
  }
  const resultRows = projectForm.resultRows
    .map((item) => ({
      ...item,
      result_name: item.result_name.trim(),
    }))
    .filter((item) => item.result_name)
  if (resultRows.length === 0) {
    message.warning('请至少配置一个标注结果')
    return null
  }
  if (hasDuplicates(resultRows.map((item) => item.result_name))) {
    message.warning('标注结果不能重复')
    return null
  }

  const fieldMap = new Map(sourceFields.value.map((item) => [item.source_field_name, item]))
  const resultOptions: AnnotationResultOptionPayload[] = resultRows.map((item, index) => ({
    result_name: item.result_name,
    result_code: item.result_code,
    sort_order: index + 1,
  }))

  return {
    project_name: projectName,
    owner_id: ownerId,
    owner_name: ownerName,
    start_date: projectForm.dateRange[0].format('YYYY-MM-DD'),
    end_date: projectForm.dateRange[1].format('YYYY-MM-DD'),
    description: projectForm.description.trim(),
    data_source: {
      source_type: projectForm.sourceType,
      source_name: projectForm.sourceName || projectForm.sourceTable,
      source_table: projectForm.sourceTable,
      description: projectForm.sourceDescription.trim(),
    },
    display_fields: displayFields.map((item, index) => ({
      source_field_name: item.source_field_name,
      field_type: item.field_type,
      display_alias: item.display_alias.trim() || item.default_label,
      sort_order: index + 1,
    })),
    annotation_items: annotationRows.map((item, index) => {
      const field = fieldMap.get(item.source_field_name as string)
      return {
        source_field_name: item.source_field_name as string,
        field_type: field?.field_type ?? 'string',
        item_alias: item.item_alias.trim() || field?.default_label || (item.source_field_name as string),
        sort_order: index + 1,
      }
    }),
    result_options: resultOptions,
  }
}

async function toggleProjectStatus(record: ProjectListItem) {
  if (!canChangeProjectStatus.value) {
    message.warning('当前角色无项目状态变更权限')
    return
  }
  const targetDisabled = record.status === 'enabled'
  const resp = targetDisabled ? await disableProject(record.id) : await enableProject(record.id)
  if (resp.code !== 'OK') {
    message.error(resp.message)
    return
  }
  message.success(targetDisabled ? '项目已停用' : '项目已启用')
  await Promise.all([loadRows(), loadFilterOptions()])
}

function confirmDeleteProject(record: ProjectListItem) {
  if (!canDeleteProject.value) {
    message.warning('当前角色无删除项目权限')
    return
  }
  if (record.status === 'enabled') {
    message.warning('请先停用项目后再删除')
    return
  }
  Modal.confirm({
    title: '删除项目',
    content: `确认删除“${record.project_name}”？删除后列表不再展示。`,
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      const resp = await deleteProject(record.id)
      if (resp.code !== 'OK') {
        message.error(resp.message)
        return
      }
      message.success('项目已删除')
      await Promise.all([loadRows(), loadFilterOptions()])
    },
  })
}

function nextRowId() {
  rowSeed.value += 1
  return rowSeed.value
}

function hasDuplicates(values: string[]) {
  return new Set(values).size !== values.length
}

function getStatusColor(status: string) {
  return status === 'enabled' ? 'success' : 'error'
}

function formatDateTime(value: string) {
  const parsed = dayjs(value)
  return parsed.isValid() ? parsed.format('YYYY-MM-DD HH:mm') : value
}

function formatCreateTime(value: string) {
  const parsed = dayjs(value)
  return parsed.isValid() ? parsed.format('YYYY-MM-DD HH:mm') : value
}

function closeDetail() {
  detailOpen.value = false
  detail.value = null
}

function editCurrentDetail() {
  if (!detail.value || !canEditProject.value) return
  const record = detail.value
  closeDetail()
  void openEditProject(record)
}

function displayFieldTitle(item: { display_alias?: string; item_alias?: string; source_field_name: string }) {
  return item.display_alias || item.item_alias || item.source_field_name
}

function ownerOptionLabel(item: ApplicationUserOption) {
  const departments = Array.isArray(item.department_name) ? item.department_name : []
  const department = departments.filter(Boolean).join(' / ')
  const detail = [department, item.title].filter(Boolean).join(' · ')
  return detail ? `${item.display_name}（${detail}）` : item.display_name
}
</script>

<template>
  <section class="page-shell project-page">
    <div class="project-toolbar">
      <a-button v-if="canCreateProject" type="primary" @click="openCreateProject">
        <template #icon><PlusOutlined /></template>
        新增项目
      </a-button>
    </div>

    <div class="project-filter-row">
      <label class="project-filter-field">
        <span>项目名称</span>
        <a-select
          v-model:value="filters.projectName"
          allow-clear
          show-search
          option-filter-prop="label"
          placeholder="请选择或搜索项目名称"
          :options="projectNameOptions"
          @change="searchProjects"
        />
      </label>
      <label class="project-filter-field">
        <span>项目负责人</span>
        <a-select
          v-model:value="filters.ownerName"
          allow-clear
          show-search
          option-filter-prop="label"
          placeholder="请选择或搜索项目负责人"
          :options="ownerNameOptions"
          @change="searchProjects"
        />
      </label>
      <label class="project-filter-field">
        <span>创建人</span>
        <a-select
          v-model:value="filters.createdBy"
          allow-clear
          show-search
          option-filter-prop="label"
          placeholder="请选择或搜索创建人"
          :options="createdByOptions"
          @change="searchProjects"
        />
      </label>
    </div>

    <div class="project-list-band">
      <a-spin :spinning="loading">
        <a-empty v-if="rows.length === 0" class="project-empty-state" description="暂无项目信息" />
        <div v-else class="project-grid">
          <article v-for="project in rows" :key="project.id" class="project-card">
            <div class="project-card-accent" />
            <div class="project-card-body">
              <div class="project-card-head">
                <button class="project-title-button" type="button" @click="viewProject(project)">
                  {{ project.project_name }}
                </button>
                <a-tag :color="getStatusColor(project.status)">{{ project.status_label }}</a-tag>
              </div>
              <div class="project-code" :title="project.project_code">{{ project.project_code }}</div>
              <div class="project-meta-stack">
                <div class="project-meta-line">
                  <span>项目负责人</span>
                  <strong>{{ project.owner_name }}</strong>
                </div>
                <div class="project-meta-line">
                  <span>项目时间范围</span>
                  <strong>{{ project.start_date }} ~ {{ project.end_date }}</strong>
                </div>
                <div class="project-meta-line">
                  <span>创建人</span>
                  <strong>{{ project.created_by }}</strong>
                </div>
                <div class="project-meta-line">
                  <span>创建时间</span>
                  <strong>{{ formatCreateTime(project.created_at) }}</strong>
                </div>
                <div class="project-meta-line project-meta-desc">
                  <span>项目描述</span>
                  <strong>{{ project.description || '暂无描述' }}</strong>
                </div>
              </div>
              <div class="project-card-actions">
                <a-button type="link" size="small" @click="viewProject(project)">
                  详情
                </a-button>
                <a-button v-if="canEditProject" type="link" size="small" @click="openEditProject(project)">
                  编辑
                </a-button>
                <a-button
                  v-if="canChangeProjectStatus"
                  type="link"
                  size="small"
                  @click="toggleProjectStatus(project)"
                >
                  {{ project.status === 'enabled' ? '停用' : '启用' }}
                </a-button>
                <a-tooltip v-if="canDeleteProject" title="删除">
                  <a-button
                    aria-label="删除项目"
                    danger
                    size="small"
                    type="text"
                    @click="confirmDeleteProject(project)"
                  >
                    <template #icon><DeleteOutlined /></template>
                  </a-button>
                </a-tooltip>
              </div>
            </div>
          </article>
        </div>
      </a-spin>
      <div class="pagination-wrapper">
        <span>{{ totalText }}</span>
        <a-pagination
          :current="pagination.current"
          :page-size="pagination.pageSize"
          :total="total"
          :show-size-changer="false"
          show-less-items
          @change="handlePageChange"
        />
      </div>
    </div>

    <a-modal
      v-model:open="projectModalOpen"
      :title="projectModalMode === 'create' ? '新增项目信息' : '编辑项目信息'"
      :confirm-loading="projectSubmitting"
      width="900px"
      ok-text="保存"
      cancel-text="取消"
      @ok="submitProject"
    >
      <a-form class="project-config-form" layout="vertical">
        <div class="form-section">
          <div class="form-section-title">基础信息</div>
          <div class="modal-form-row two-col">
            <label class="modal-field required">
              <span>项目名称</span>
              <a-input
                v-model:value="projectForm.projectName"
                :disabled="projectModalMode === 'edit'"
                allow-clear
                show-count
                :maxlength="20"
                placeholder="全局唯一，不超过20个字符"
              />
            </label>
            <label class="modal-field required">
              <span>项目负责人</span>
              <a-select
                v-model:value="projectForm.ownerId"
                allow-clear
                show-search
                :loading="ownersLoading"
                option-filter-prop="label"
                placeholder="请选择项目负责人"
                :options="ownerSelectOptions"
                @change="handleOwnerChange"
              />
            </label>
          </div>
          <div class="modal-form-row">
            <label class="modal-field required">
              <span>项目时间范围</span>
              <a-range-picker
                v-model:value="projectForm.dateRange"
                format="YYYY-MM-DD"
                style="width: 100%"
                :placeholder="['开始日期', '结束日期']"
              />
            </label>
          </div>
          <div class="modal-form-row">
            <label class="modal-field textarea-field">
              <span>项目描述</span>
              <a-textarea
                v-model:value="projectForm.description"
                :rows="3"
                show-count
                :maxlength="200"
                placeholder="简要描述项目内容"
              />
            </label>
          </div>
        </div>

        <div class="form-section">
          <div class="form-section-title">业务信息</div>
          <div class="modal-form-row two-col">
            <label class="modal-field required">
              <span>依赖数据源</span>
              <a-select
                v-model:value="projectForm.sourceTable"
                allow-clear
                show-search
                option-filter-prop="label"
                placeholder="请选择依赖数据源"
                :options="dataSourceSelectOptions"
                @change="handleSourceChange"
              />
            </label>
            <label class="modal-field">
              <span>数据源描述</span>
              <a-input
                v-model:value="projectForm.sourceDescription"
                allow-clear
                show-count
                :maxlength="200"
                placeholder="选填，简要说明数据源用途或范围"
              />
            </label>
          </div>

          <div v-if="!projectForm.sourceTable" class="empty-config-hint compact">
            请选择依赖数据源，以配置任务列表字段与标注项。
          </div>

          <div v-else class="business-config-expanded">
            <div class="modal-form-row config-row">
              <div class="modal-field required">
                <span>任务列表字段</span>
                <div class="config-control">
                  <div class="config-help">
                    勾选需展示在任务列表中的字段，并可设置列表列展示别名（留空则用默认名）。
                  </div>
                  <a-spin :spinning="fieldsLoading">
                    <div class="field-picker-list">
                      <div
                        v-for="field in projectForm.displayFieldRows"
                        :key="field.source_field_name"
                        class="field-picker-row"
                        :class="{
                          'is-checked': field.checked,
                          'is-dragging': draggedDisplayFieldName === field.source_field_name,
                          'is-drag-over': displayFieldDropTargetName === field.source_field_name,
                        }"
                        @dragover="handleDisplayFieldDragOver($event, field)"
                        @dragleave="handleDisplayFieldDragLeave(field)"
                        @drop="handleDisplayFieldDrop($event, field)"
                      >
                        <span
                          class="field-drag-handle"
                          :draggable="field.checked"
                          title="拖动调整展示顺序"
                          @dragstart="handleDisplayFieldDragStart($event, field)"
                          @dragend="handleDisplayFieldDragEnd"
                        >
                          <HolderOutlined />
                        </span>
                        <a-checkbox v-model:checked="field.checked" />
                        <div class="field-tech-name">
                          <strong>{{ field.source_field_name }}</strong>
                        </div>
                        <a-input
                          v-model:value="field.display_alias"
                          class="field-alias-input"
                          :disabled="!field.checked"
                          maxlength="120"
                          placeholder="列表展示名"
                        />
                      </div>
                    </div>
                  </a-spin>
                </div>
              </div>
            </div>

            <div class="modal-form-row config-row">
              <div class="modal-field required">
                <span>标注项</span>
                <div class="config-control">
                  <div class="config-help">
                    每项选择一个数据源字段，并填写标注弹窗内的展示名称（选填则使用字段默认名）。
                  </div>
                  <div class="dynamic-list">
                    <div v-for="row in projectForm.annotationRows" :key="row.row_id" class="dynamic-row">
                      <a-select
                        v-model:value="row.source_field_name"
                        class="dynamic-select"
                        allow-clear
                        show-search
                        option-filter-prop="label"
                        placeholder="数据源字段"
                        :options="fieldSelectOptions"
                      />
                      <a-input
                        v-model:value="row.item_alias"
                        class="dynamic-input"
                        maxlength="120"
                        placeholder="标注项展示名称（选填）"
                      />
                      <a-button
                        aria-label="删除标注项"
                        size="small"
                        type="text"
                        :disabled="projectForm.annotationRows.length <= 1"
                        @click="removeAnnotationRow(row.row_id)"
                      >
                        <template #icon><DeleteOutlined /></template>
                      </a-button>
                    </div>
                    <a-button type="dashed" block @click="addAnnotationRow">
                      <template #icon><PlusOutlined /></template>
                      增加标注项
                    </a-button>
                  </div>
                </div>
              </div>
            </div>

            <div class="modal-form-row config-row">
              <div class="modal-field required">
                <span>标注结果</span>
                <div class="config-control">
                  <div class="dynamic-list">
                    <div v-for="row in projectForm.resultRows" :key="row.row_id" class="dynamic-row compact">
                      <a-input
                        v-model:value="row.result_name"
                        class="dynamic-input"
                        maxlength="80"
                        placeholder="标注结果"
                      />
                      <a-button
                        aria-label="删除标注结果"
                        size="small"
                        type="text"
                        :disabled="projectForm.resultRows.length <= 1"
                        @click="removeResultRow(row.row_id)"
                      >
                        <template #icon><DeleteOutlined /></template>
                      </a-button>
                    </div>
                    <a-button type="dashed" block @click="addResultRow">
                      <template #icon><PlusOutlined /></template>
                      增加标注结果项
                    </a-button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </a-form>
    </a-modal>

    <a-modal
      v-model:open="detailOpen"
      title="项目详情"
      width="1320px"
      :footer="null"
      @cancel="closeDetail"
    >
      <a-spin :spinning="detailLoading">
        <template v-if="detail">
          <div class="project-detail-modal-content">
            <div class="project-detail-hero">
              <div class="project-detail-mark">项</div>
              <div class="project-detail-title-block">
                <div class="project-detail-title-row">
                  <h2>{{ detail.project_name }}</h2>
                  <a-tag :color="getStatusColor(detail.status)">{{ detail.status_label }}</a-tag>
                </div>
                <p>{{ detail.project_code }}</p>
              </div>
            </div>

            <div class="project-detail-summary">
              <div class="project-detail-summary-item">
                <span>项目负责人</span>
                <strong>{{ detail.owner_name }}</strong>
              </div>
              <div class="project-detail-summary-item">
                <span>项目时间范围</span>
                <strong>{{ detail.start_date }} ~ {{ detail.end_date }}</strong>
              </div>
              <div class="project-detail-summary-item">
                <span>依赖数据源</span>
                <strong>{{ detail.data_source.source_table }}</strong>
              </div>
              <div class="project-detail-summary-item">
                <span>创建人</span>
                <strong>{{ detail.created_by }}</strong>
              </div>
              <div class="project-detail-summary-item">
                <span>创建时间</span>
                <strong>{{ formatDateTime(detail.created_at) }}</strong>
              </div>
              <div class="project-detail-summary-item">
                <span>最近更新</span>
                <strong>{{ detail.updated_by }} / {{ formatDateTime(detail.updated_at) }}</strong>
              </div>
            </div>

            <div class="project-detail-description-grid">
              <div class="project-detail-section">
                <div class="project-detail-section-title">项目描述</div>
                <p class="project-detail-text">{{ detail.description || '-' }}</p>
              </div>

              <div class="project-detail-section">
                <div class="project-detail-section-title">数据源描述</div>
                <p class="project-detail-text">{{ detail.data_source.description || '-' }}</p>
              </div>
            </div>

            <div class="project-detail-config-grid">
              <div class="project-detail-config-panel">
                <div class="project-detail-section-title">任务列表字段</div>
                <div class="project-detail-chip-list">
                  <a-tag
                    v-for="item in detail.display_fields"
                    :key="item.id"
                    class="project-detail-chip"
                  >
                    {{ displayFieldTitle(item) }}
                    <span>{{ item.source_field_name }}</span>
                  </a-tag>
                  <span v-if="detail.display_fields.length === 0" class="project-detail-empty">-</span>
                </div>
              </div>

              <div class="project-detail-config-panel">
                <div class="project-detail-section-title">标注配置</div>
                <div class="project-detail-annotation-grid">
                  <div class="project-detail-subsection">
                    <div class="project-detail-subtitle">标注项</div>
                    <div class="project-detail-chip-list">
                      <a-tag
                        v-for="item in detail.annotation_items"
                        :key="item.id"
                        class="project-detail-chip"
                      >
                        {{ displayFieldTitle(item) }}
                        <span>{{ item.source_field_name }}</span>
                      </a-tag>
                      <span v-if="detail.annotation_items.length === 0" class="project-detail-empty">-</span>
                    </div>
                  </div>

                  <div class="project-detail-subsection">
                    <div class="project-detail-subtitle">标注结果</div>
                    <div class="project-detail-result-list">
                      <a-tag
                        v-for="item in detail.result_options"
                        :key="item.id"
                        class="project-detail-result"
                      >
                        {{ item.result_name }}
                      </a-tag>
                      <span v-if="detail.result_options.length === 0" class="project-detail-empty">-</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="project-detail-footer">
            <a-button v-if="canEditProject" type="primary" @click="editCurrentDetail">
              <template #icon><EditOutlined /></template>
              编辑
            </a-button>
            <a-button @click="closeDetail">关闭</a-button>
          </div>
        </template>
      </a-spin>
    </a-modal>
  </section>
</template>
