<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { message, Modal } from 'ant-design-vue'
import { PlusOutlined, ReloadOutlined, UploadOutlined } from '@ant-design/icons-vue'
import {
  commitSceneCategoryImport,
  createSceneCategory,
  deleteSceneCategory,
  fetchLevel1Candidates,
  fetchLevel2Candidates,
  fetchProjectOptions,
  fetchSceneCategories,
  sceneAreas,
  updateSceneCategory,
  validateSceneCategoryImport,
  type CategoryCandidate,
  type ImportIssue,
  type ImportRow,
  type ProjectOption,
  type SceneArea,
  type SceneCategoryItem,
} from '../api/sceneCategories'
import { hasButton } from '../session/sessionState'

const projects = ref<ProjectOption[]>([])
const rows = ref<SceneCategoryItem[]>([])
const loading = ref(false)

const filters = reactive<{
  projectId?: number
  level1Name: string
  level2Name: string
  level3Name: string
  area?: SceneArea
}>({
  projectId: undefined,
  level1Name: '',
  level2Name: '',
  level3Name: '',
  area: undefined,
})

const columns = [
  { title: '所属项目', dataIndex: 'project_name', key: 'project_name', width: 190 },
  { title: '一级分类', key: 'level_1', width: 210 },
  { title: '二级分类', key: 'level_2', width: 210 },
  { title: '三级分类', key: 'level_3', width: 250 },
  { title: '关键词', key: 'keywords', width: 190 },
  { title: '作用区域', dataIndex: 'area', key: 'area', width: 120 },
  { title: '备注', dataIndex: 'remark', key: 'remark', width: 180 },
  { title: '操作', key: 'actions', width: 130, fixed: 'right' },
]

const importIssueColumns = [
  { title: '行号', dataIndex: 'row_number', key: 'row_number', width: 72 },
  { title: '字段', dataIndex: 'field', key: 'field', width: 150 },
  { title: '说明', dataIndex: 'message', key: 'message' },
]

const createOpen = ref(false)
const createStep = ref(0)
const level1Options = ref<CategoryCandidate[]>([])
const level2Options = ref<CategoryCandidate[]>([])
const createSubmitting = ref(false)
const createForm = reactive({
  projectId: undefined as number | undefined,
  level1Mode: 'existing' as 'existing' | 'new',
  level1Id: undefined as number | undefined,
  level1Name: '',
  level1Definition: '',
  level2Mode: 'existing' as 'existing' | 'new',
  level2Id: undefined as number | undefined,
  level2Name: '',
  level2Definition: '',
  level3Name: '',
  level3Definition: '',
  keywordsText: '',
  area: '中国大陆' as SceneArea,
  remark: '',
})

const editOpen = ref(false)
const editSubmitting = ref(false)
const editContext = ref<SceneCategoryItem | null>(null)
const editForm = reactive({
  level3Name: '',
  level3Definition: '',
  keywordsText: '',
  area: '中国大陆' as SceneArea,
  remark: '',
})

const importOpen = ref(false)
const importText = ref('')
const importErrors = ref<ImportIssue[]>([])
const importWarnings = ref<ImportIssue[]>([])
const importBatchId = ref('')
const importSummary = ref('')
const importValidating = ref(false)
const importCommitting = ref(false)

const totalText = computed(() => `${rows.value.length} 条三级分类`)
const canCreateScene = computed(() => hasButton('button.information.scene.create'))
const canImportScene = computed(() => hasButton('button.information.scene.import'))
const canEditScene = computed(() => hasButton('button.information.scene.edit'))
const canDeleteScene = computed(() => hasButton('button.information.scene.delete'))

onMounted(async () => {
  await loadProjects()
  await loadRows()
})

watch(
  () => createForm.level1Id,
  async () => {
    if (createForm.level1Mode === 'existing' && createForm.level1Id) {
      await loadLevel2Options(createForm.level1Id)
    }
  },
)

async function loadProjects() {
  projects.value = await fetchProjectOptions()
}

async function loadRows() {
  loading.value = true
  try {
    const data = await fetchSceneCategories({
      projectId: filters.projectId,
      level1Name: filters.level1Name.trim() || undefined,
      level2Name: filters.level2Name.trim() || undefined,
      level3Name: filters.level3Name.trim() || undefined,
      area: filters.area,
    })
    rows.value = data.items
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.projectId = undefined
  filters.level1Name = ''
  filters.level2Name = ''
  filters.level3Name = ''
  filters.area = undefined
  void loadRows()
}

async function openCreate() {
  if (!canCreateScene.value) {
    message.warning('当前角色无新增场景分类权限')
    return
  }
  createStep.value = 0
  Object.assign(createForm, {
    projectId: filters.projectId ?? projects.value[0]?.id,
    level1Mode: 'existing',
    level1Id: undefined,
    level1Name: '',
    level1Definition: '',
    level2Mode: 'existing',
    level2Id: undefined,
    level2Name: '',
    level2Definition: '',
    level3Name: '',
    level3Definition: '',
    keywordsText: '',
    area: '中国大陆',
    remark: '',
  })
  createOpen.value = true
  await handleCreateProjectChange()
}

async function handleCreateProjectChange() {
  level1Options.value = []
  level2Options.value = []
  createForm.level1Id = undefined
  createForm.level2Id = undefined
  if (!createForm.projectId) return
  level1Options.value = await fetchLevel1Candidates(createForm.projectId)
  if (level1Options.value.length > 0) {
    createForm.level1Mode = 'existing'
    createForm.level1Id = level1Options.value[0].id
    await loadLevel2Options(createForm.level1Id)
  } else {
    createForm.level1Mode = 'new'
    createForm.level2Mode = 'new'
  }
}

async function loadLevel2Options(level1Id: number) {
  level2Options.value = await fetchLevel2Candidates(level1Id)
  if (level2Options.value.length > 0) {
    createForm.level2Mode = 'existing'
    createForm.level2Id = level2Options.value[0].id
  } else {
    createForm.level2Mode = 'new'
    createForm.level2Id = undefined
  }
}

function setLevel1Mode(mode: 'existing' | 'new') {
  createForm.level1Mode = mode
  createForm.level2Id = undefined
  level2Options.value = []
  if (mode === 'new') {
    createForm.level2Mode = 'new'
  } else if (createForm.level1Id) {
    void loadLevel2Options(createForm.level1Id)
  }
}

function setLevel2Mode(mode: 'existing' | 'new') {
  createForm.level2Mode = mode
}

function nextCreateStep() {
  if (createStep.value === 0) {
    if (!createForm.projectId) return message.warning('请选择所属项目')
    if (createForm.level1Mode === 'existing' && !createForm.level1Id) {
      return message.warning('请选择一级分类')
    }
    if (createForm.level1Mode === 'new' && !createForm.level1Name.trim()) {
      return message.warning('请填写一级分类名称')
    }
  }
  if (createStep.value === 1) {
    if (createForm.level2Mode === 'existing' && !createForm.level2Id) {
      return message.warning('请选择二级分类')
    }
    if (createForm.level2Mode === 'new' && !createForm.level2Name.trim()) {
      return message.warning('请填写二级分类名称')
    }
  }
  createStep.value += 1
}

async function submitCreate() {
  if (!createForm.projectId || !createForm.level3Name.trim()) {
    message.warning('请补全三级分类名称')
    return
  }
  createSubmitting.value = true
  try {
    const resp = await createSceneCategory({
      project_id: createForm.projectId,
      level_1:
        createForm.level1Mode === 'existing'
          ? { mode: 'existing', id: createForm.level1Id }
          : {
              mode: 'new',
              name: createForm.level1Name,
              definition: createForm.level1Definition,
            },
      level_2:
        createForm.level2Mode === 'existing'
          ? { mode: 'existing', id: createForm.level2Id }
          : {
              mode: 'new',
              name: createForm.level2Name,
              definition: createForm.level2Definition,
            },
      level_3_name: createForm.level3Name,
      level_3_definition: createForm.level3Definition,
      keywords: splitKeywords(createForm.keywordsText),
      area: createForm.area,
      remark: createForm.remark,
    })
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    message.success('场景分类已新增')
    createOpen.value = false
    await loadRows()
  } finally {
    createSubmitting.value = false
  }
}

function openEdit(record: SceneCategoryItem) {
  if (!canEditScene.value) {
    message.warning('当前角色无编辑场景分类权限')
    return
  }
  editContext.value = record
  Object.assign(editForm, {
    level3Name: record.level_3_name,
    level3Definition: record.level_3_definition,
    keywordsText: record.keywords.join(';'),
    area: record.area,
    remark: record.remark,
  })
  editOpen.value = true
}

async function submitEdit() {
  if (!editContext.value) return
  editSubmitting.value = true
  try {
    const resp = await updateSceneCategory(editContext.value.level_3_id, {
      level_3_name: editForm.level3Name,
      level_3_definition: editForm.level3Definition,
      keywords: splitKeywords(editForm.keywordsText),
      area: editForm.area,
      remark: editForm.remark,
    })
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    message.success('三级分类已更新')
    editOpen.value = false
    await loadRows()
  } finally {
    editSubmitting.value = false
  }
}

function confirmDelete(record: SceneCategoryItem) {
  if (!canDeleteScene.value) {
    message.warning('当前角色无删除场景分类权限')
    return
  }
  Modal.confirm({
    title: '删除三级分类',
    content: `确认删除“${record.level_3_name}”？本地适配版会执行软删除。`,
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
      await loadRows()
    },
  })
}

function openImport() {
  if (!canImportScene.value) {
    message.warning('当前角色无批量导入权限')
    return
  }
  importOpen.value = true
  importText.value = ''
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = ''
}

function beforeUpload(file: File) {
  const reader = new FileReader()
  reader.onload = () => {
    importText.value = String(reader.result ?? '')
  }
  reader.readAsText(file, 'utf-8')
  return false
}

async function validateImport() {
  const parsedRows = parseCsvRows(importText.value)
  if (parsedRows.length === 0) {
    message.warning('请上传或粘贴至少一行导入数据')
    return
  }
  importValidating.value = true
  try {
    const resp = await validateSceneCategoryImport(parsedRows)
    importErrors.value = resp.data.errors
    importWarnings.value = resp.data.warnings
    importBatchId.value = resp.data.import_batch_id ?? ''
    importSummary.value = `共 ${resp.data.summary.total} 行，通过 ${resp.data.summary.valid} 行`
    if (resp.code === 'OK') {
      message.success('导入校验通过')
    } else {
      message.error(resp.message)
    }
  } finally {
    importValidating.value = false
  }
}

async function commitImport() {
  if (!importBatchId.value) {
    message.warning('请先完成导入校验')
    return
  }
  importCommitting.value = true
  try {
    const resp = await commitSceneCategoryImport(importBatchId.value)
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    message.success(`已写入 ${resp.data.created} 条场景分类`)
    importOpen.value = false
    await loadRows()
  } finally {
    importCommitting.value = false
  }
}

function splitKeywords(value: string): string[] {
  return value
    .replace(/，/g, ';')
    .replace(/,/g, ';')
    .split(';')
    .map((item) => item.trim())
    .filter(Boolean)
}

function parseCsvRows(value: string): ImportRow[] {
  const clean = value.trim().replace(/^\uFEFF/, '')
  if (!clean) return []
  const [headerLine, ...lines] = clean.split(/\r?\n/).filter((line) => line.trim())
  const headers = splitCsvLine(headerLine).map((item) => item.trim().replace(/^\uFEFF/, ''))
  const readCell = (cells: string[], key: string) => cells[headers.indexOf(key)]?.trim() ?? ''
  return lines.map((line) => {
    const cells = splitCsvLine(line)
    return {
      project_id: Number(readCell(cells, 'project_id')),
      level_1_name: readCell(cells, 'level_1_name'),
      level_1_definition: readCell(cells, 'level_1_definition'),
      level_2_name: readCell(cells, 'level_2_name'),
      level_2_definition: readCell(cells, 'level_2_definition'),
      level_3_name: readCell(cells, 'level_3_name'),
      level_3_definition: readCell(cells, 'level_3_definition'),
      keywords: readCell(cells, 'keywords'),
      area: (readCell(cells, 'area') || '中国大陆') as SceneArea,
      remark: readCell(cells, 'remark'),
    }
  })
}

function splitCsvLine(line: string): string[] {
  const cells: string[] = []
  let current = ''
  let inQuote = false
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index]
    const next = line[index + 1]
    if (char === '"' && next === '"') {
      current += '"'
      index += 1
    } else if (char === '"') {
      inQuote = !inQuote
    } else if (char === ',' && !inQuote) {
      cells.push(current)
      current = ''
    } else {
      current += char
    }
  }
  cells.push(current)
  return cells
}
</script>

<template>
  <section class="page-shell scene-page">
    <div class="page-head">
      <div>
        <h1 class="page-title">场景信息</h1>
        <p class="page-subtitle">按一级分类、二级分类、三级分类维护场景分类树。</p>
      </div>
      <a-space>
        <a-button @click="loadRows">
          <template #icon><ReloadOutlined /></template>
          刷新
        </a-button>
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

    <div class="filter-band">
      <a-select
        v-model:value="filters.projectId"
        allow-clear
        class="filter-control"
        placeholder="所属项目"
      >
        <a-select-option v-for="project in projects" :key="project.id" :value="project.id">
          {{ project.name }}
        </a-select-option>
      </a-select>
      <a-input v-model:value="filters.level1Name" class="filter-control" placeholder="一级分类" />
      <a-input v-model:value="filters.level2Name" class="filter-control" placeholder="二级分类" />
      <a-input v-model:value="filters.level3Name" class="filter-control" placeholder="三级分类" />
      <a-select v-model:value="filters.area" allow-clear class="filter-control" placeholder="作用区域">
        <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
          {{ area }}
        </a-select-option>
      </a-select>
      <a-space class="filter-actions">
        <a-button type="primary" @click="loadRows">查询</a-button>
        <a-button @click="resetFilters">重置</a-button>
      </a-space>
    </div>

    <div class="table-band">
      <div class="table-meta">
        <span>场景分类路径</span>
        <span>{{ totalText }}</span>
      </div>
      <a-table
        :columns="columns"
        :data-source="rows"
        :loading="loading"
        :pagination="{ pageSize: 8, showSizeChanger: false }"
        :scroll="{ x: 1480 }"
        row-key="level_3_id"
        size="middle"
      >
        <template #bodyCell="{ column, record }">
          <template v-if="column.key === 'level_1'">
            <div class="path-name">{{ record.level_1_name }}</div>
            <div class="path-definition">{{ record.level_1_definition }}</div>
          </template>
          <template v-else-if="column.key === 'level_2'">
            <div class="path-name">{{ record.level_2_name }}</div>
            <div class="path-definition">{{ record.level_2_definition }}</div>
          </template>
          <template v-else-if="column.key === 'level_3'">
            <div class="path-name">{{ record.level_3_name }}</div>
            <div class="path-definition">{{ record.level_3_definition }}</div>
          </template>
          <template v-else-if="column.key === 'keywords'">
            <a-space wrap :size="[4, 4]">
              <a-tag v-for="keyword in record.keywords" :key="keyword">{{ keyword }}</a-tag>
            </a-space>
          </template>
          <template v-else-if="column.key === 'actions'">
            <a-space v-if="canEditScene || canDeleteScene">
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
        </template>
      </a-table>
    </div>

    <a-modal v-model:open="createOpen" width="760px" title="新增场景分类" :footer="null">
      <a-steps :current="createStep" size="small" class="wizard-steps">
        <a-step title="一级分类" />
        <a-step title="二级分类" />
        <a-step title="三级分类" />
      </a-steps>
      <div v-if="createStep === 0" class="wizard-panel">
        <a-form layout="vertical">
          <a-form-item label="所属项目" required>
            <a-select v-model:value="createForm.projectId" @change="handleCreateProjectChange">
              <a-select-option v-for="project in projects" :key="project.id" :value="project.id">
                {{ project.name }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="一级分类维护方式" required>
            <a-radio-group :value="createForm.level1Mode" @change="setLevel1Mode($event.target.value)">
              <a-radio-button value="existing">选择已有</a-radio-button>
              <a-radio-button value="new">新增一级分类</a-radio-button>
            </a-radio-group>
          </a-form-item>
          <template v-if="createForm.level1Mode === 'existing'">
            <a-form-item label="一级分类" required>
              <a-select v-model:value="createForm.level1Id">
                <a-select-option v-for="item in level1Options" :key="item.id" :value="item.id">
                  {{ item.name }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </template>
          <template v-else>
            <a-form-item label="一级分类名称" required>
              <a-input v-model:value="createForm.level1Name" />
            </a-form-item>
            <a-form-item label="一级分类定义">
              <a-textarea v-model:value="createForm.level1Definition" :rows="3" />
            </a-form-item>
          </template>
        </a-form>
      </div>
      <div v-else-if="createStep === 1" class="wizard-panel">
        <a-form layout="vertical">
          <a-form-item label="二级分类维护方式" required>
            <a-radio-group :value="createForm.level2Mode" @change="setLevel2Mode($event.target.value)">
              <a-radio-button value="existing" :disabled="createForm.level1Mode === 'new'">
                选择已有
              </a-radio-button>
              <a-radio-button value="new">新增二级分类</a-radio-button>
            </a-radio-group>
          </a-form-item>
          <template v-if="createForm.level2Mode === 'existing'">
            <a-form-item label="二级分类" required>
              <a-select v-model:value="createForm.level2Id">
                <a-select-option v-for="item in level2Options" :key="item.id" :value="item.id">
                  {{ item.name }}
                </a-select-option>
              </a-select>
            </a-form-item>
          </template>
          <template v-else>
            <a-form-item label="二级分类名称" required>
              <a-input v-model:value="createForm.level2Name" />
            </a-form-item>
            <a-form-item label="二级分类定义">
              <a-textarea v-model:value="createForm.level2Definition" :rows="3" />
            </a-form-item>
          </template>
        </a-form>
      </div>
      <div v-else class="wizard-panel">
        <a-form layout="vertical">
          <a-form-item label="三级分类名称" required>
            <a-input v-model:value="createForm.level3Name" />
          </a-form-item>
          <a-form-item label="三级分类定义">
            <a-textarea v-model:value="createForm.level3Definition" :rows="3" />
          </a-form-item>
          <a-form-item label="关键词">
            <a-input v-model:value="createForm.keywordsText" placeholder="用分号、逗号分隔" />
          </a-form-item>
          <a-form-item label="作用区域" required>
            <a-select v-model:value="createForm.area">
              <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
                {{ area }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="备注">
            <a-textarea v-model:value="createForm.remark" :rows="2" />
          </a-form-item>
        </a-form>
      </div>
      <div class="modal-footer-row">
        <a-button :disabled="createStep === 0" @click="createStep -= 1">上一步</a-button>
        <a-button v-if="createStep < 2" type="primary" @click="nextCreateStep">下一步</a-button>
        <a-button v-else type="primary" :loading="createSubmitting" @click="submitCreate">
          完成
        </a-button>
      </div>
    </a-modal>

    <a-modal
      v-model:open="editOpen"
      width="680px"
      title="编辑三级分类"
      :confirm-loading="editSubmitting"
      @ok="submitEdit"
    >
      <div v-if="editContext" class="readonly-path">
        {{ editContext.project_name }} / {{ editContext.level_1_name }} / {{ editContext.level_2_name }}
      </div>
      <a-form layout="vertical">
        <a-form-item label="三级分类名称" required>
          <a-input v-model:value="editForm.level3Name" />
        </a-form-item>
        <a-form-item label="三级分类定义">
          <a-textarea v-model:value="editForm.level3Definition" :rows="3" />
        </a-form-item>
        <a-form-item label="关键词">
          <a-input v-model:value="editForm.keywordsText" />
        </a-form-item>
        <a-form-item label="作用区域" required>
          <a-select v-model:value="editForm.area">
            <a-select-option v-for="area in sceneAreas" :key="area" :value="area">
              {{ area }}
            </a-select-option>
          </a-select>
        </a-form-item>
        <a-form-item label="备注">
          <a-textarea v-model:value="editForm.remark" :rows="2" />
        </a-form-item>
      </a-form>
    </a-modal>

    <a-modal
      v-model:open="importOpen"
      width="860px"
      title="场景分类批量导入"
      :footer="null"
    >
      <div class="import-actions">
        <a-button href="/api/v1/scene-categories/import-template" target="_blank">下载模板</a-button>
        <a-upload accept=".csv" :before-upload="beforeUpload" :show-upload-list="false">
          <a-button>
            <template #icon><UploadOutlined /></template>
            上传 CSV
          </a-button>
        </a-upload>
      </div>
      <a-textarea
        v-model:value="importText"
        :rows="8"
        class="import-textarea"
        placeholder="上传模板文件后会自动填充，也可以直接粘贴 CSV 内容"
      />
      <a-space class="import-submit">
        <a-button type="primary" :loading="importValidating" @click="validateImport">
          校验数据
        </a-button>
        <a-button
          :disabled="!importBatchId"
          :loading="importCommitting"
          type="primary"
          @click="commitImport"
        >
          写入数据
        </a-button>
        <span class="import-summary">{{ importSummary }}</span>
      </a-space>
      <a-alert
        v-if="importWarnings.length"
        show-icon
        type="warning"
        message="存在不会阻断写入的提示，例如已有一级/二级分类定义不会被覆盖。"
      />
      <a-table
        v-if="importErrors.length || importWarnings.length"
        :columns="importIssueColumns"
        :data-source="[...importErrors, ...importWarnings]"
        :pagination="false"
        class="issue-table"
        row-key="message"
        size="small"
      />
    </a-modal>
  </section>
</template>
