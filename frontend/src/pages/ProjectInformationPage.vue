<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import dayjs from 'dayjs'
import { Modal } from 'ant-design-vue'
import { PlusOutlined } from '@ant-design/icons-vue'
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
import type { AnnotationConditionPayload } from '../api/annotation'
import { projectStatusOptions } from '../constants/enums'
import {
  currentProject,
  currentProjectId,
  refreshProjectContext,
} from '../session/projectContext'
import { hasButton } from '../session/sessionState'
import ModuleListToolbar from '../components/layout/ModuleListToolbar.vue'
import ProjectDetailModal from './project-information/ProjectDetailModal.vue'
import ProjectFormModal from './project-information/ProjectFormModal.vue'
import ProjectListPanel from './project-information/ProjectListPanel.vue'
import type {
  EditableDisplayField,
  ProjectFormState,
} from './project-information/types'
import { feedback } from '../utils/feedback'
import { cleanFieldDisplayName, fieldInfoText } from '../utils/fieldLabels'
import {
  clearFieldErrors,
  createFieldErrors,
  FORM_ERROR_SUMMARY,
  hasFieldErrors,
  replaceFieldErrors,
  type FieldErrors,
} from '../utils/formErrors'
import { useActionGuard } from '../utils/useActionGuard'
import { validateAnnotationCondition } from './annotation/conditionContract'
import {
  defaultDataDisplayModules,
  ensureResultCode,
  inferPositiveResultCodes,
  makeEditableResultCode,
  normalizeCoverageConditions,
  toCoverageFieldOptions,
  toPositiveResultOptions,
} from './project-information/dataDisplayConfig'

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
const { runOnce: runActionOnce } = useActionGuard()
const editingProjectId = ref<number | null>(null)
const initialProjectPayloadSnapshot = ref('')
const rowSeed = ref(20)
const draggedDisplayFieldName = ref<string | null>(null)
const displayFieldDropTargetName = ref<string | null>(null)
const projectFormErrors = createFieldErrors()

const projectForm = reactive<ProjectFormState>({
  projectName: '',
  ownerId: '',
  ownerName: '',
  dateRange: null,
  description: '',
  sourceConnectionCode: '',
  sourceName: '',
  sourceIdentifier: undefined,
  sourceDescription: '',
  dataDisplayModules: defaultDataDisplayModules(),
  positiveResultCodes: [],
  coverageConditions: [],
  displayFieldRows: [],
  annotationRows: [],
  resultRows: [],
})

const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref<ProjectDetail | null>(null)
const statusActionLockedProjectIds = ref<Set<number>>(new Set())

const dataSourceSelectOptions = computed(() =>
  dataSources.value.map((item) => ({
    label: item.source_name,
    value: item.source_identifier,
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
  sourceFields.value.map((item) => {
    return {
      label: item.source_field_name,
      title: fieldInfoText(item.source_field_name, item.field_type, item.default_label),
      value: item.source_field_name,
    }
  }),
)
const coverageFieldOptions = computed(() => toCoverageFieldOptions(projectForm.displayFieldRows))
const positiveResultOptions = computed(() => toPositiveResultOptions(projectForm.resultRows))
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
  initialProjectPayloadSnapshot.value = ''
  sourceFields.value = []
  clearFieldErrors(projectFormErrors)
  Object.assign(projectForm, {
    projectName: '',
    ownerId: '',
    ownerName: '',
    dateRange: null,
    description: '',
    sourceConnectionCode: '',
    sourceName: '',
    sourceIdentifier: undefined,
    sourceDescription: '',
    dataDisplayModules: defaultDataDisplayModules(),
    positiveResultCodes: [],
    coverageConditions: [],
    displayFieldRows: [],
    annotationRows: [{ row_id: nextRowId(), source_field_name: undefined, item_alias: '' }],
    resultRows: [{ row_id: nextRowId(), result_name: '', result_code: makeEditableResultCode() }],
  })
}

async function openCreateProject() {
  if (!canCreateProject.value) {
    feedback.warning('当前角色无新增项目权限', { scope: 'project-create' })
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
    feedback.warning('当前角色无编辑项目权限', { scope: 'project-edit' })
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
      sourceConnectionCode: item.data_source.connection_code,
      sourceName: item.data_source.source_name,
      sourceIdentifier: item.data_source.source_identifier,
      sourceDescription: item.data_source.description,
      dataDisplayModules: item.data_display_config?.display_modules?.length
        ? item.data_display_config.display_modules
        : defaultDataDisplayModules(),
      positiveResultCodes: item.data_display_config?.positive_result_codes ?? [],
      coverageConditions: (item.data_display_config?.coverage_conditions ?? []).map((condition) => ({
        source_field_name: condition.source_field_name,
        field_type: condition.field_type,
        operator: condition.operator,
        filter_value: condition.filter_value,
        filter_value_end: condition.filter_value_end,
        logic_relation: condition.logic_relation,
        sort_order: condition.sort_order,
      })),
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
      item.data_source.source_identifier,
      item.display_fields,
      () => fetchProjectDataSourceFields(item.id),
    )
    initialProjectPayloadSnapshot.value = serializeProjectPayload(projectDetailToSavePayload(item))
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

async function handleSourceChange(sourceIdentifier: string | undefined) {
  clearFieldErrors(projectFormErrors, ['sourceIdentifier', 'displayFields', 'annotationRows', 'resultRows', 'dataDisplayConfig'])
  const source = dataSources.value.find((item) => item.source_identifier === sourceIdentifier)
  projectForm.sourceConnectionCode = source?.connection_code ?? ''
  projectForm.sourceName = source?.source_name ?? ''
  projectForm.sourceIdentifier = sourceIdentifier
  projectForm.sourceDescription = source?.description ?? ''
  projectForm.coverageConditions = []
  projectForm.annotationRows = [{ row_id: nextRowId(), source_field_name: undefined, item_alias: '' }]
  await loadFieldsForSource(sourceIdentifier, [], (identifier) =>
    fetchDataSourceFields(identifier, source?.connection_code),
  )
}

function handleOwnerChange(ownerId: string | undefined) {
  clearFieldErrors(projectFormErrors, ['ownerId'])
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
  sourceIdentifier: string | undefined,
  selectedRows: ProjectDisplayField[] = [],
  loadFields: (sourceIdentifier: string) => Promise<DataSourceField[]> = fetchDataSourceFields,
) {
  sourceFields.value = []
  projectForm.displayFieldRows = []
  if (!sourceIdentifier) return
  fieldsLoading.value = true
  try {
    sourceFields.value = await loadFields(sourceIdentifier)
    const selectedMap = new Map(selectedRows.map((item) => [item.source_field_name, item]))
    const nextRows = sourceFields.value.map((item) => {
      const selected = selectedMap.get(item.source_field_name)
      return {
        ...item,
        checked: Boolean(selected),
        display_alias: cleanFieldDisplayName(selected?.display_alias ?? item.default_label, item.source_field_name),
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
    syncCoverageConditions()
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

function syncCoverageConditions() {
  const fieldNames = new Set(coverageFieldOptions.value.map((item) => item.source_field_name))
  projectForm.coverageConditions = projectForm.coverageConditions.filter((item) =>
    fieldNames.has(item.source_field_name),
  )
}

function handleCoverageConditionsChange(conditions: AnnotationConditionPayload[]) {
  clearFieldErrors(projectFormErrors, ['dataDisplayConfig'])
  projectForm.coverageConditions = conditions
}

function addAnnotationRow() {
  clearFieldErrors(projectFormErrors, ['annotationRows'])
  projectForm.annotationRows.push({
    row_id: nextRowId(),
    source_field_name: undefined,
    item_alias: '',
  })
}

function removeAnnotationRow(rowId: number) {
  if (projectForm.annotationRows.length <= 1) return
  clearFieldErrors(projectFormErrors, ['annotationRows'])
  projectForm.annotationRows = projectForm.annotationRows.filter((item) => item.row_id !== rowId)
}

function addResultRow() {
  clearFieldErrors(projectFormErrors, ['resultRows'])
  projectForm.resultRows.push({
    row_id: nextRowId(),
    result_name: '',
    result_code: makeEditableResultCode(),
  })
}

function removeResultRow(rowId: number) {
  if (projectForm.resultRows.length <= 1) return
  clearFieldErrors(projectFormErrors, ['resultRows'])
  projectForm.resultRows = projectForm.resultRows.filter((item) => item.row_id !== rowId)
  const validCodes = new Set(projectForm.resultRows.map((item) => item.result_code).filter(Boolean))
  projectForm.positiveResultCodes = projectForm.positiveResultCodes.filter((item) => validCodes.has(item))
}

async function submitProject() {
  await runActionOnce('project-submit', async () => {
    if (projectSubmitting.value) return
    const payload = buildSavePayload()
    if (!payload) return
    if (
      projectModalMode.value === 'edit' &&
      initialProjectPayloadSnapshot.value === serializeProjectPayload(payload)
    ) {
      feedback.info('未检测到变更', { scope: 'project-submit' })
      return
    }
    projectSubmitting.value = true
    try {
      const resp =
        projectModalMode.value === 'create'
          ? await createProject(payload)
          : await updateProject(editingProjectId.value as number, payload)
      if (resp.code !== 'OK') {
        feedback.error(resp.message, { scope: 'project-submit' })
        return
      }
      feedback.success(projectModalMode.value === 'create' ? '项目信息已新增' : '项目信息已更新', {
        scope: 'project-submit',
      })
      projectModalOpen.value = false
      await Promise.all([loadRows(), loadFilterOptions(), refreshProjectContext()])
    } finally {
      projectSubmitting.value = false
    }
  })
}

function projectDetailToSavePayload(item: ProjectDetail): ProjectSavePayload {
  return {
    project_name: item.project_name,
    owner_id: item.owner_id,
    owner_name: item.owner_name,
    start_date: item.start_date,
    end_date: item.end_date,
    description: item.description,
    data_display_config: {
      display_modules: item.data_display_config?.display_modules?.length
        ? item.data_display_config.display_modules
        : defaultDataDisplayModules(),
      positive_result_codes: item.data_display_config?.positive_result_codes ?? [],
      coverage_conditions: (item.data_display_config?.coverage_conditions ?? []).map((condition) => ({
        source_field_name: condition.source_field_name,
        field_type: condition.field_type,
        operator: condition.operator,
        filter_value: condition.filter_value,
        filter_value_end: condition.filter_value_end,
        logic_relation: condition.logic_relation,
        sort_order: condition.sort_order,
      })),
    },
    data_source: {
      connection_code: item.data_source.connection_code,
      source_name: item.data_source.source_name,
      source_identifier: item.data_source.source_identifier,
      description: item.data_source.description,
    },
    display_fields: [...item.display_fields]
      .sort((left, right) => left.sort_order - right.sort_order)
      .map((field, index) => ({
        source_field_name: field.source_field_name,
        field_type: field.field_type,
        display_alias: field.display_alias,
        sort_order: index + 1,
      })),
    annotation_items: [...item.annotation_items]
      .sort((left, right) => left.sort_order - right.sort_order)
      .map((field, index) => ({
        source_field_name: field.source_field_name,
        field_type: field.field_type,
        item_alias: field.item_alias,
        sort_order: index + 1,
      })),
    result_options: [...item.result_options]
      .sort((left, right) => left.sort_order - right.sort_order)
      .map((option, index) => ({
        result_name: option.result_name,
        result_code: option.result_code,
        sort_order: index + 1,
      })),
  }
}

function serializeProjectPayload(payload: ProjectSavePayload) {
  const coverageConditions = payload.data_display_config.coverage_conditions.map((condition, index, rows) => ({
    source_field_name: condition.source_field_name.trim(),
    field_type: condition.field_type.trim(),
    operator: condition.operator.trim(),
    filter_value: String(condition.filter_value ?? '').trim(),
    filter_value_end: String(condition.filter_value_end ?? '').trim(),
    logic_relation: index < rows.length - 1 ? String(condition.logic_relation ?? '').trim() || 'and' : '',
    sort_order: index + 1,
  }))
  return JSON.stringify({
    project_name: payload.project_name.trim(),
    owner_id: payload.owner_id.trim(),
    owner_name: payload.owner_name.trim(),
    start_date: payload.start_date,
    end_date: payload.end_date,
    description: payload.description.trim(),
    data_display_config: {
      display_modules: normalizeStringList(payload.data_display_config.display_modules),
      positive_result_codes: normalizeStringList(payload.data_display_config.positive_result_codes),
      coverage_conditions: coverageConditions,
    },
    data_source: {
      connection_code: payload.data_source.connection_code.trim(),
      source_name: payload.data_source.source_name.trim(),
      source_identifier: payload.data_source.source_identifier.trim(),
      description: payload.data_source.description.trim(),
    },
    display_fields: payload.display_fields.map((field, index) => ({
      source_field_name: field.source_field_name.trim(),
      field_type: field.field_type.trim(),
      display_alias: cleanFieldDisplayName(field.display_alias, field.source_field_name),
      sort_order: index + 1,
    })),
    annotation_items: payload.annotation_items.map((field, index) => ({
      source_field_name: field.source_field_name.trim(),
      field_type: field.field_type.trim(),
      item_alias: cleanFieldDisplayName(field.item_alias, field.source_field_name),
      sort_order: index + 1,
    })),
    result_options: payload.result_options.map((option, index) => ({
      result_name: option.result_name.trim(),
      result_code: String(option.result_code ?? '').trim(),
      sort_order: index + 1,
    })),
  })
}

function normalizeStringList(values: string[]) {
  const normalized: string[] = []
  values.forEach((value) => {
    const clean = String(value ?? '').trim()
    if (clean && !normalized.includes(clean)) normalized.push(clean)
  })
  return normalized
}

function buildSavePayload(): ProjectSavePayload | null {
  const projectName = projectForm.projectName.trim()
  const selectedOwner = projectOwners.value.find((item) => item.external_uid === projectForm.ownerId)
  const ownerId = (selectedOwner?.external_uid ?? projectForm.ownerId).trim()
  const ownerName = (selectedOwner?.display_name ?? projectForm.ownerName).trim()
  const errors: FieldErrors = {}
  if (!projectName) {
    errors.projectName = '请输入项目名称'
  }
  if (!ownerName) {
    errors.ownerId = '请输入项目负责人'
  }
  if (!projectForm.dateRange?.[0] || !projectForm.dateRange?.[1]) {
    errors.dateRange = '请选择项目时间范围'
  }
  if (!projectForm.sourceIdentifier) {
    errors.sourceIdentifier = '请选择依赖数据源'
  }
  const displayFields = projectForm.displayFieldRows.filter((item) => item.checked)
  if (projectForm.sourceIdentifier && displayFields.length === 0) {
    errors.displayFields = '请至少勾选一个任务列表展示字段'
  }
  const annotationRows = projectForm.annotationRows.filter((item) => item.source_field_name)
  if (projectForm.sourceIdentifier && annotationRows.length === 0) {
    errors.annotationRows = '请至少配置一个标注项'
  } else if (hasDuplicates(annotationRows.map((item) => item.source_field_name as string))) {
    errors.annotationRows = '标注项不能选择重复字段'
  }
  const resultRows = projectForm.resultRows
    .map((item) => ({
      ...item,
      result_name: item.result_name.trim(),
      result_code: ensureResultCode(item),
    }))
    .filter((item) => item.result_name)
  if (projectForm.sourceIdentifier && resultRows.length === 0) {
    errors.resultRows = '请至少配置一个标注结果'
  } else if (hasDuplicates(resultRows.map((item) => item.result_name))) {
    errors.resultRows = '标注结果不能重复'
  }
  const resultCodes = new Set(resultRows.map((item) => item.result_code as string))
  let positiveResultCodes = projectForm.positiveResultCodes.filter((item) => resultCodes.has(item))
  if (projectForm.sourceIdentifier && positiveResultCodes.length === 0) {
    positiveResultCodes = inferPositiveResultCodes(resultRows)
  }
  if (projectForm.sourceIdentifier && positiveResultCodes.length === 0) {
    errors.dataDisplayConfig = '请至少选择一个准确结果定义'
  }
  const normalizedCoverageConditions = normalizeCoverageConditions(
    projectForm.coverageConditions,
    coverageFieldOptions.value,
  )
  const coverageFieldByName = new Map(coverageFieldOptions.value.map((item) => [item.source_field_name, item]))
  const coverageError = normalizedCoverageConditions
    .map((condition, index) => validateAnnotationCondition(condition, index, coverageFieldByName.get(condition.source_field_name)))
    .find(Boolean)
  if (coverageError) {
    errors.dataDisplayConfig = coverageError
  }
  if (hasFieldErrors(errors)) {
    replaceFieldErrors(projectFormErrors, errors)
    feedback.warning(FORM_ERROR_SUMMARY, { scope: 'project-submit' })
    return null
  }
  clearFieldErrors(projectFormErrors)
  const dateRange = projectForm.dateRange
  const sourceIdentifier = projectForm.sourceIdentifier
  if (!dateRange || !sourceIdentifier) return null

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
    start_date: dateRange[0].format('YYYY-MM-DD'),
    end_date: dateRange[1].format('YYYY-MM-DD'),
    description: projectForm.description.trim(),
    data_display_config: {
      display_modules: projectForm.dataDisplayModules.length
        ? projectForm.dataDisplayModules
        : defaultDataDisplayModules(),
      positive_result_codes: positiveResultCodes,
      coverage_conditions: normalizedCoverageConditions,
    },
    data_source: {
      connection_code: projectForm.sourceConnectionCode,
      source_name: projectForm.sourceName || sourceIdentifier,
      source_identifier: sourceIdentifier,
      description: projectForm.sourceDescription.trim(),
    },
    display_fields: displayFields.map((item, index) => ({
      source_field_name: item.source_field_name,
      field_type: item.field_type,
      display_alias: cleanFieldDisplayName(item.display_alias, cleanFieldDisplayName(item.default_label, item.source_field_name)),
      sort_order: index + 1,
    })),
    annotation_items: annotationRows.map((item, index) => {
      const field = fieldMap.get(item.source_field_name as string)
      return {
        source_field_name: item.source_field_name as string,
        field_type: field?.field_type ?? 'string',
        item_alias: cleanFieldDisplayName(
          item.item_alias,
          cleanFieldDisplayName(field?.default_label, item.source_field_name as string),
        ),
        sort_order: index + 1,
      }
    }),
    result_options: resultOptions,
  }
}

async function toggleProjectStatus(record: ProjectListItem) {
  if (!canChangeProjectStatus.value) {
    feedback.warning('当前角色无项目状态变更权限', { scope: 'project-status' })
    return
  }
  if (statusActionLockedProjectIds.value.has(record.id)) {
    feedback.warning('项目状态正在变更，请稍候', {
      key: `project-status-action-${record.id}`,
    })
    return
  }
  lockProjectStatusAction(record.id)
  const targetDisabled = record.status === 'enabled'
  const wasCurrentProject = currentProjectId.value === record.id
  const hadCurrentProject = Boolean(currentProjectId.value)
  try {
    const resp = targetDisabled ? await disableProject(record.id) : await enableProject(record.id)
    if (resp.code !== 'OK') {
      feedback.error(resp.message, { key: `project-status-action-${record.id}` })
      return
    }
    patchProjectStatus(record.id, resp.data.status as ProjectListItem['status'], resp.data.status_label)
    await refreshProjectContext(!targetDisabled && !hadCurrentProject ? record.id : undefined)
    feedback.success(projectStatusFeedback(targetDisabled, wasCurrentProject), {
      key: `project-status-action-${record.id}`,
    })
  } finally {
    unlockProjectStatusAction(record.id)
  }
}

function patchProjectStatus(projectId: number, status: ProjectListItem['status'], statusLabel: string) {
  rows.value = rows.value.map((item) =>
    item.id === projectId ? { ...item, status, status_label: statusLabel } : item,
  )
  filterOptionRows.value = filterOptionRows.value.map((item) =>
    item.id === projectId ? { ...item, status, status_label: statusLabel } : item,
  )
  if (detail.value?.id === projectId) {
    detail.value = { ...detail.value, status, status_label: statusLabel }
  }
}

function projectStatusFeedback(targetDisabled: boolean, wasCurrentProject: boolean) {
  if (!targetDisabled) return '项目已启用'
  if (!wasCurrentProject) return '项目已停用'
  return currentProject.value
    ? `项目已停用，当前项目已切换为 ${currentProject.value.name}`
    : '项目已停用，当前暂无可用项目'
}

function lockProjectStatusAction(projectId: number) {
  statusActionLockedProjectIds.value = new Set(statusActionLockedProjectIds.value).add(projectId)
}

function unlockProjectStatusAction(projectId: number) {
  const next = new Set(statusActionLockedProjectIds.value)
  next.delete(projectId)
  statusActionLockedProjectIds.value = next
}

function confirmDeleteProject(record: ProjectListItem) {
  if (!canDeleteProject.value) {
    feedback.warning('当前角色无删除项目权限', { scope: 'project-delete' })
    return
  }
  if (record.status === 'enabled') {
    feedback.warning('请先停用项目后再删除', { scope: 'project-delete' })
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
        feedback.error(resp.message, { scope: 'project-delete' })
        return
      }
      feedback.success('项目已删除', { scope: 'project-delete' })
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

function closeDetail() {
  detailOpen.value = false
  detail.value = null
}

function handleDetailOpenChange(open: boolean) {
  if (open) {
    detailOpen.value = true
    return
  }
  closeDetail()
}

function editCurrentDetail() {
  if (!detail.value || !canEditProject.value) return
  const record = detail.value
  closeDetail()
  void openEditProject(record)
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
    <div class="scene-filter-panel project-filter-panel">
      <ModuleListToolbar title="项目列表" :summary="`共 ${total} 条项目`">
        <template #actions>
          <a-button v-if="canCreateProject" type="primary" @click="openCreateProject">
            <template #icon><PlusOutlined /></template>
            快速创建
          </a-button>
        </template>
      </ModuleListToolbar>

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
          />
        </label>
        <label class="project-filter-field">
          <span>项目状态</span>
          <a-select
            v-model:value="filters.status"
            allow-clear
            placeholder="请选择状态"
            :options="projectStatusOptions"
          />
        </label>
        <a-space class="scene-filter-actions project-filter-actions">
          <a-button type="primary" @click="searchProjects">查询</a-button>
          <a-button @click="resetFilters">重置</a-button>
        </a-space>
      </div>
    </div>

    <ProjectListPanel
      :rows="rows"
      :loading="loading"
      :total="total"
      :current="pagination.current"
      :page-size="pagination.pageSize"
      :can-edit-project="canEditProject"
      :can-change-project-status="canChangeProjectStatus"
      :can-delete-project="canDeleteProject"
      @view="viewProject"
      @edit="openEditProject"
      @toggle-status="toggleProjectStatus"
      @delete="confirmDeleteProject"
      @page-change="handlePageChange"
    />

    <ProjectFormModal
      v-model:open="projectModalOpen"
      :mode="projectModalMode"
      :submitting="projectSubmitting"
      :owners-loading="ownersLoading"
      :fields-loading="fieldsLoading"
      :project-form="projectForm"
      :field-errors="projectFormErrors"
      :data-source-select-options="dataSourceSelectOptions"
      :owner-select-options="ownerSelectOptions"
      :field-select-options="fieldSelectOptions"
      :coverage-field-options="coverageFieldOptions"
      :positive-result-options="positiveResultOptions"
      :dragged-display-field-name="draggedDisplayFieldName"
      :display-field-drop-target-name="displayFieldDropTargetName"
      @ok="submitProject"
      @owner-change="handleOwnerChange"
      @source-change="handleSourceChange"
      @clear-field-error="(key) => clearFieldErrors(projectFormErrors, [key])"
      @display-field-drag-start="handleDisplayFieldDragStart"
      @display-field-drag-over="handleDisplayFieldDragOver"
      @display-field-drag-leave="handleDisplayFieldDragLeave"
      @display-field-drop="handleDisplayFieldDrop"
      @display-field-drag-end="handleDisplayFieldDragEnd"
      @add-annotation="addAnnotationRow"
      @remove-annotation="removeAnnotationRow"
      @add-result="addResultRow"
      @remove-result="removeResultRow"
      @coverage-conditions-change="handleCoverageConditionsChange"
    />

    <ProjectDetailModal
      :open="detailOpen"
      :loading="detailLoading"
      :detail="detail"
      :can-edit-project="canEditProject"
      @update:open="handleDetailOpenChange"
      @edit="editCurrentDetail"
    />
  </section>
</template>
