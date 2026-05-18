<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { message } from 'ant-design-vue'
import {
  CloudDownloadOutlined,
  DownOutlined,
  FileExcelTwoTone,
  LoadingOutlined,
  UpOutlined,
  UploadOutlined,
} from '@ant-design/icons-vue'
import {
  commitSceneCategoryImport,
  validateSceneCategoryImportFile,
  type ImportIssue,
} from '../../api/sceneCategories'

const props = defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  imported: []
}>()

const importIssueColumns = [
  { title: '行号', dataIndex: 'row_number', key: 'row_number', width: 72 },
  { title: '字段', dataIndex: 'field', key: 'field', width: 150 },
  { title: '说明', dataIndex: 'message', key: 'message' },
]

const importStep = ref(0)
const importFile = ref<File | null>(null)
const importErrors = ref<ImportIssue[]>([])
const importWarnings = ref<ImportIssue[]>([])
const importBatchId = ref('')
const importSummary = ref('')
const importTotalRows = ref(0)
const importWrittenRows = ref<number | null>(null)
const importValidating = ref(false)
const importCommitting = ref(false)
const importIssuesExpanded = ref(true)
const importValidatedFileKey = ref('')

const importBusy = computed(() => importValidating.value || importCommitting.value)
const importIssues = computed(() => [...importErrors.value, ...importWarnings.value])
const importIssueTitle = computed(() =>
  importErrors.value.length ? '校验错误信息' : '校验提示信息',
)
const importResultStatus = computed(() => {
  if (importValidating.value) return '校验中'
  if (importErrors.value.length) return '校验失败'
  if (importBatchId.value) return '校验通过'
  if (importFile.value) return importStep.value === 1 ? '待校验' : '已上传'
  return ''
})
const importResultClass = computed(() => ({
  checking: importValidating.value,
  failed: importErrors.value.length > 0,
  passed: Boolean(importBatchId.value),
}))
const importCommitStatus = computed(() => {
  if (importCommitting.value) return '写入中'
  if (importWrittenRows.value !== null) return '已写入'
  return '待写入'
})
const importCommitSummary = computed(() => {
  const written = importWrittenRows.value ?? 0
  return `共 ${importTotalRows.value} 行，已写入 ${written} 行`
})
const importPrimaryButtonText = computed(() => {
  if (importStep.value === 0) return '下一步'
  if (importStep.value === 1) return importBatchId.value && !importErrors.value.length ? '下一步' : '校验数据'
  if (importWrittenRows.value !== null) return '完成'
  return '写入数据'
})
const importPrimaryDisabled = computed(() => {
  if (importValidating.value || importCommitting.value) return true
  return importStep.value === 2 && !importBatchId.value
})

watch(
  () => props.open,
  (open) => {
    if (open) {
      resetImport()
    }
  },
)

function resetImport() {
  importStep.value = 0
  importFile.value = null
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = ''
  importTotalRows.value = 0
  importWrittenRows.value = null
  importIssuesExpanded.value = true
  importValidatedFileKey.value = ''
}

function handleOpenChange(open: boolean) {
  emit('update:open', open)
}

function beforeUpload(file: File) {
  if (!file.name.toLowerCase().endsWith('.xlsx')) {
    message.warning('请上传 .xlsx 格式的 Excel 文件')
    return false
  }
  importFile.value = file
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = ''
  importTotalRows.value = 0
  importWrittenRows.value = null
  importIssuesExpanded.value = true
  importValidatedFileKey.value = ''
  return false
}

function toggleImportIssues() {
  importIssuesExpanded.value = !importIssuesExpanded.value
}

async function validateImport() {
  if (!importFile.value) {
    message.warning('请先上传文件')
    return
  }
  const fileKey = currentImportFileKey()
  if (importValidatedFileKey.value === fileKey) {
    return
  }
  importValidating.value = true
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = '正在校验文件内容，请稍候'
  importTotalRows.value = 0
  importWrittenRows.value = null
  importIssuesExpanded.value = true
  try {
    const resp = await validateSceneCategoryImportFile(importFile.value)
    importErrors.value = resp.data.errors
    importWarnings.value = resp.data.warnings
    importBatchId.value = resp.data.import_batch_id ?? ''
    importValidatedFileKey.value = fileKey
    importTotalRows.value = resp.data.summary.total
    importSummary.value = `共 ${resp.data.summary.total} 行，通过 ${resp.data.summary.valid} 行`
    importStep.value = 1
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
    importWrittenRows.value = resp.data.created
    emit('imported')
  } finally {
    importCommitting.value = false
  }
}

function currentImportFileKey() {
  if (!importFile.value) return ''
  return `${importFile.value.name}:${importFile.value.size}:${importFile.value.lastModified}`
}

function nextImportStep() {
  if (importStep.value === 0) {
    if (!importFile.value) {
      message.warning('请先上传文件')
      return
    }
    importStep.value = 1
    return
  }
  if (importStep.value === 1) {
    if (importBatchId.value && !importErrors.value.length) {
      importStep.value = 2
      return
    }
    void validateImport()
    return
  }
  if (importWrittenRows.value !== null) {
    emit('update:open', false)
    importStep.value = 0
    return
  }
  void commitImport()
}

function importIssueRowKey(record: ImportIssue) {
  return `${record.row_number}-${record.field}-${record.message}`
}
</script>

<template>
  <a-modal
    :open="open"
    width="720px"
    title="批量导入"
    wrap-class-name="scene-import-modal-wrap"
    :closable="!importBusy"
    :footer="null"
    :mask-closable="!importBusy"
    @update:open="handleOpenChange"
  >
    <a-steps :current="importStep" size="small" class="import-steps">
      <a-step title="上传文件" description="下载模板并上传" />
      <a-step title="校验数据" description="检查格式与必填项" />
      <a-step title="写入数据" description="导入至当前项目场景分类" />
    </a-steps>

    <div v-if="importStep === 0" class="import-upload-panel">
      <div class="import-upload-card">
        <div class="import-upload-title">1、下载 Excel 数据模板，填写信息</div>
        <div class="import-file-mark primary">
          <FileExcelTwoTone two-tone-color="#14804a" />
          <span>XLSX</span>
        </div>
        <a-button href="/api/v1/scene-categories/import-template" target="_blank">
          <template #icon><CloudDownloadOutlined /></template>
          下载模板
        </a-button>
      </div>
      <div class="import-upload-card" :class="{ selected: importFile }">
        <div class="import-upload-title">2、上传填写好的 Excel 文件</div>
        <div class="import-file-mark muted">
          <FileExcelTwoTone two-tone-color="#9cc7ad" />
          <span>XLSX</span>
        </div>
        <div v-if="importFile" class="import-upload-state">
          <strong>{{ importFile.name }}</strong>
          <span>文件已上传，点击下一步开始校验</span>
        </div>
        <a-upload accept=".xlsx" :before-upload="beforeUpload" :show-upload-list="false">
          <a-button>
            <template #icon><UploadOutlined /></template>
            {{ importFile ? '重新上传' : '上传文件' }}
          </a-button>
        </a-upload>
      </div>
    </div>

    <div v-else-if="importStep === 1" class="import-check-panel">
      <div class="import-ready-card compact" :class="importResultClass">
        <span v-if="importResultStatus" class="import-result-badge">{{ importResultStatus }}</span>
        <LoadingOutlined v-if="importValidating" class="import-checking-icon" />
        <strong>{{ importFile?.name || '未选择文件' }}</strong>
        <span>{{ importSummary }}</span>
      </div>
    </div>

    <div v-else class="import-commit-panel">
      <div class="import-ready-card compact passed" :class="{ checking: importCommitting }">
        <span class="import-result-badge">{{ importCommitStatus }}</span>
        <LoadingOutlined v-if="importCommitting" class="import-checking-icon" />
        <strong>{{ importFile?.name || '未选择文件' }}</strong>
        <span>{{ importCommitSummary }}</span>
      </div>
    </div>

    <div v-if="importIssues.length" class="import-issue-panel">
      <div class="import-issue-header">
        <div>
          <strong>{{ importIssueTitle }}</strong>
          <span>{{ importErrors.length ? '修正后请重新上传校验' : '以下提示不会阻断写入' }}</span>
        </div>
        <a-button
          class="import-issue-toggle"
          shape="circle"
          size="small"
          :title="importIssuesExpanded ? '收起明细' : '展开明细'"
          @click="toggleImportIssues"
        >
          <template #icon>
            <UpOutlined v-if="importIssuesExpanded" />
            <DownOutlined v-else />
          </template>
        </a-button>
      </div>
      <a-alert
        v-if="importIssuesExpanded && importWarnings.length && !importErrors.length"
        show-icon
        type="warning"
        message="存在不会阻断写入的提示，例如已有一级/二级分类定义不会被覆盖。"
      />
      <a-table
        v-if="importIssuesExpanded"
        :columns="importIssueColumns"
        :data-source="importIssues"
        :pagination="false"
        :row-key="importIssueRowKey"
        :scroll="{ y: 220 }"
        class="issue-table"
        size="small"
      />
    </div>
    <div class="import-footer-row">
      <a-button v-if="importWrittenRows === null" :disabled="importBusy" @click="emit('update:open', false)">
        取消
      </a-button>
      <a-button
        v-if="importWrittenRows === null"
        :disabled="importStep === 0 || importBusy"
        @click="importStep -= 1"
      >
        上一步
      </a-button>
      <a-button
        type="primary"
        :loading="importStep <= 1 ? importValidating : importCommitting"
        :disabled="importPrimaryDisabled"
        @click="nextImportStep"
      >
        {{ importPrimaryButtonText }}
      </a-button>
    </div>
  </a-modal>
</template>
