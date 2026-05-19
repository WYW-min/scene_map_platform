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
  commitStandardRuleImport,
  validateStandardRuleImportFile,
  validateStandardRuleImportRows,
  type ImportIssue,
  type StandardRuleImportRow,
} from '../../api/standardRules'

const props = defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  imported: []
}>()

const issueColumns = [
  { title: '行号', dataIndex: 'row_number', key: 'row_number', width: 72 },
  { title: '字段', dataIndex: 'field', key: 'field', width: 150 },
  { title: '说明', dataIndex: 'message', key: 'message' },
]

const importStep = ref(0)
const importFile = ref<File | null>(null)
const importRows = ref<StandardRuleImportRow[]>([])
const importErrors = ref<ImportIssue[]>([])
const importWarnings = ref<ImportIssue[]>([])
const importBatchId = ref('')
const importSummary = ref('')
const importTotalRows = ref(0)
const importWrittenRules = ref<number | null>(null)
const importWrittenItems = ref(0)
const importValidating = ref(false)
const importCommitting = ref(false)
const issuesExpanded = ref(true)

const importBusy = computed(() => importValidating.value || importCommitting.value)
const importIssues = computed(() => [...importErrors.value, ...importWarnings.value])
const issueTitle = computed(() => (importErrors.value.length ? '校验错误信息' : '校验提示信息'))
const resultStatus = computed(() => {
  if (importValidating.value) return '校验中'
  if (importErrors.value.length) return '校验失败'
  if (importBatchId.value) return '校验通过'
  if (importFile.value) return importStep.value === 1 ? '待校验' : '已上传'
  return ''
})
const resultClass = computed(() => ({
  checking: importValidating.value,
  failed: importErrors.value.length > 0,
  passed: Boolean(importBatchId.value),
}))
const commitStatus = computed(() => {
  if (importCommitting.value) return '写入中'
  if (importWrittenRules.value !== null) return '已写入'
  return '待写入'
})
const commitSummary = computed(() =>
  importWrittenRules.value === null
    ? `共 ${importTotalRows.value} 行，已写入 0 条规则`
    : `共 ${importTotalRows.value} 行，已写入 ${importWrittenRules.value} 条规则 / ${importWrittenItems.value} 条规则项`,
)
const primaryText = computed(() => {
  if (importStep.value === 0) return '下一步'
  if (importStep.value === 1) return importBatchId.value && !importErrors.value.length ? '下一步' : '校验数据'
  if (importWrittenRules.value !== null) return '完成'
  return '写入数据'
})

watch(
  () => props.open,
  (open) => {
    if (open) resetImport()
  },
)

function resetImport() {
  importStep.value = 0
  importFile.value = null
  importRows.value = []
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = ''
  importTotalRows.value = 0
  importWrittenRules.value = null
  importWrittenItems.value = 0
  issuesExpanded.value = true
}

function beforeUpload(file: File) {
  if (!file.name.toLowerCase().endsWith('.xlsx')) {
    message.warning('请上传 .xlsx 格式的 Excel 文件')
    return false
  }
  importFile.value = file
  importRows.value = []
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = ''
  importTotalRows.value = 0
  importWrittenRules.value = null
  importWrittenItems.value = 0
  issuesExpanded.value = true
  return false
}

async function validateImport() {
  if (!importFile.value && importRows.value.length === 0) {
    message.warning('请先上传文件')
    return
  }
  importValidating.value = true
  importErrors.value = []
  importWarnings.value = []
  importBatchId.value = ''
  importSummary.value = '正在校验文件内容，请稍候'
  importWrittenRules.value = null
  importWrittenItems.value = 0
  try {
    const resp =
      importRows.value.length > 0
        ? await validateStandardRuleImportRows(importRows.value)
        : await validateStandardRuleImportFile(importFile.value!)
    importErrors.value = resp.data.errors
    importWarnings.value = resp.data.warnings
    importBatchId.value = resp.data.import_batch_id ?? ''
    importRows.value = resp.data.rows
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
    const resp = await commitStandardRuleImport(importBatchId.value)
    if (resp.code !== 'OK') {
      message.error(resp.message)
      return
    }
    importWrittenRules.value = resp.data.created_rules
    importWrittenItems.value = resp.data.created_items
    emit('imported')
  } finally {
    importCommitting.value = false
  }
}

function nextStep() {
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
  if (importWrittenRules.value !== null) {
    emit('update:open', false)
    return
  }
  void commitImport()
}

function issueRowKey(record: ImportIssue) {
  return `${record.row_number}-${record.field}-${record.message}`
}

function updateImportRow(index: number, key: keyof StandardRuleImportRow, value: string | number) {
  importRows.value[index] = { ...importRows.value[index], [key]: value }
  importBatchId.value = ''
}
</script>

<template>
  <a-modal
    :open="open"
    width="920px"
    title="批量导入标准规则"
    wrap-class-name="scene-import-modal-wrap rule-import-modal-wrap"
    :closable="!importBusy"
    :footer="null"
    :mask-closable="!importBusy"
    @update:open="emit('update:open', $event)"
  >
    <a-steps :current="importStep" size="small" class="import-steps">
      <a-step title="上传文件" description="下载模板并上传" />
      <a-step title="校验数据" description="检查规则和规则项" />
      <a-step title="写入数据" description="创建未发布规则" />
    </a-steps>

    <div v-if="importStep === 0" class="import-upload-panel">
      <div class="import-upload-card">
        <div class="import-upload-title">1、下载 Excel 数据模板，填写信息</div>
        <div class="import-file-mark primary">
          <FileExcelTwoTone two-tone-color="#14804a" />
          <span>XLSX</span>
        </div>
        <a-button href="/api/v1/rules/import-template" target="_blank">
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
      <div class="import-ready-card compact" :class="resultClass">
        <span v-if="resultStatus" class="import-result-badge">{{ resultStatus }}</span>
        <LoadingOutlined v-if="importValidating" class="import-checking-icon" />
        <strong>{{ importFile?.name || '已编辑导入行' }}</strong>
        <span>{{ importSummary }}</span>
      </div>
    </div>

    <div v-else class="import-commit-panel">
      <div class="import-ready-card compact passed" :class="{ checking: importCommitting }">
        <span class="import-result-badge">{{ commitStatus }}</span>
        <LoadingOutlined v-if="importCommitting" class="import-checking-icon" />
        <strong>{{ importFile?.name || '已编辑导入行' }}</strong>
        <span>{{ commitSummary }}</span>
      </div>
    </div>

    <div v-if="importIssues.length" class="import-issue-panel">
      <div class="import-issue-header">
        <div>
          <strong>{{ issueTitle }}</strong>
          <span>{{ importErrors.length ? '可在下方修正错误行后重新校验' : '以下提示不会阻断写入' }}</span>
        </div>
        <a-button
          class="import-issue-toggle"
          shape="circle"
          size="small"
          :title="issuesExpanded ? '收起明细' : '展开明细'"
          @click="issuesExpanded = !issuesExpanded"
        >
          <template #icon>
            <UpOutlined v-if="issuesExpanded" />
            <DownOutlined v-else />
          </template>
        </a-button>
      </div>
      <a-table
        v-if="issuesExpanded"
        :columns="issueColumns"
        :data-source="importIssues"
        :pagination="false"
        :row-key="issueRowKey"
        :scroll="{ y: 180 }"
        class="issue-table"
        size="small"
      />
      <div v-if="issuesExpanded && importErrors.length && importRows.length" class="rule-import-edit-grid">
        <div class="rule-import-edit-head">错误行在线修正</div>
        <div v-for="(row, index) in importRows" :key="`${row.source_row_number}-${index}`" class="rule-import-edit-row">
          <span>{{ row.source_row_number ?? index + 1 }}</span>
          <a-input :value="row.project_reference" placeholder="所属项目" @change="updateImportRow(index, 'project_reference', $event.target.value)" />
          <a-input :value="row.level_1_name" placeholder="一级分类" @change="updateImportRow(index, 'level_1_name', $event.target.value)" />
          <a-input :value="row.level_2_name" placeholder="二级分类" @change="updateImportRow(index, 'level_2_name', $event.target.value)" />
          <a-input :value="row.level_3_name" placeholder="三级分类" @change="updateImportRow(index, 'level_3_name', $event.target.value)" />
          <a-input :value="row.rule_name" placeholder="规则名称" @change="updateImportRow(index, 'rule_name', $event.target.value)" />
          <a-input :value="row.source_field_name" placeholder="字段" @change="updateImportRow(index, 'source_field_name', $event.target.value)" />
          <a-input :value="row.operator" placeholder="操作符" @change="updateImportRow(index, 'operator', $event.target.value)" />
          <a-input :value="row.compare_value" placeholder="比较值" @change="updateImportRow(index, 'compare_value', $event.target.value)" />
          <a-input :value="String(row.weight)" placeholder="权重" @change="updateImportRow(index, 'weight', Number($event.target.value || 0))" />
          <a-input :value="row.logic_relation" placeholder="且/或" @change="updateImportRow(index, 'logic_relation', $event.target.value)" />
        </div>
      </div>
    </div>

    <div class="import-footer-row">
      <a-button v-if="importWrittenRules === null" :disabled="importBusy" @click="emit('update:open', false)">
        取消
      </a-button>
      <a-button
        v-if="importWrittenRules === null"
        :disabled="importStep === 0 || importBusy"
        @click="importStep -= 1"
      >
        上一步
      </a-button>
      <a-button
        type="primary"
        :loading="importStep <= 1 ? importValidating : importCommitting"
        :disabled="importBusy"
        @click="nextStep"
      >
        {{ primaryText }}
      </a-button>
    </div>
  </a-modal>
</template>
