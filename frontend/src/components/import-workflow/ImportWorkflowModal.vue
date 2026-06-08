<script setup lang="ts">
import { toRef } from 'vue'
import {
  CloudDownloadOutlined,
  DownOutlined,
  FileExcelTwoTone,
  LoadingOutlined,
  SyncOutlined,
  UpOutlined,
  UploadOutlined,
} from '@ant-design/icons-vue'
import { useImportWorkflow } from './useImportWorkflow'
import type { ImportCommitOutcome, ImportJobDetail, ImportValidateResult } from './types'

const props = withDefaults(defineProps<{
  open: boolean
  projectId?: number
  title: string
  width?: string
  templateFileName: string
  validateStepDescription: string
  commitStepDescription: string
  missingProjectMessage: string
  uploadFallbackName?: string
  downloadTemplate: () => Promise<Blob>
  validateFile: (
    projectId: number,
    file: File,
    onProgress: (detail: ImportJobDetail) => void,
  ) => Promise<ImportValidateResult>
  commitImport: (
    batchId: string,
    totalRows: number,
    onProgress: (detail: ImportJobDetail) => void,
  ) => Promise<ImportCommitOutcome>
  pauseImport?: (batchId: string) => Promise<ImportJobDetail | void>
  resetImport?: (
    batchId: string,
    onProgress: (detail: ImportJobDetail) => void,
  ) => Promise<ImportJobDetail | void>
  refreshImportStatus?: (batchId: string) => Promise<ImportJobDetail>
  cancelImport?: (batchId: string) => Promise<void>
  formatPendingCommitSummary?: (totalRows: number) => string
  formatCommitProgressSummary?: (detail: ImportJobDetail, totalRows: number) => string
  formatCompletedCommitSummary?: (detail: ImportJobDetail, totalRows: number) => string
}>(), {
  width: '920px',
  uploadFallbackName: '未选择文件',
})

const emit = defineEmits<{
  'update:open': [value: boolean]
  imported: []
}>()

const workflow = useImportWorkflow({
  open: toRef(props, 'open'),
  projectId: toRef(props, 'projectId'),
  templateFileName: props.templateFileName,
  missingProjectMessage: props.missingProjectMessage,
  downloadTemplate: props.downloadTemplate,
  validateFile: props.validateFile,
  commitImport: props.commitImport,
  pauseImport: props.pauseImport,
  resetImport: props.resetImport,
  refreshImportStatus: props.refreshImportStatus,
  cancelImport: props.cancelImport,
  formatPendingCommitSummary: props.formatPendingCommitSummary,
  formatCommitProgressSummary: props.formatCommitProgressSummary,
  formatCompletedCommitSummary: props.formatCompletedCommitSummary,
  onImported: () => emit('imported'),
  close: () => emit('update:open', false),
})

const issueColumns = [
  { title: '类型', dataIndex: 'issue_type_label', key: 'issue_type', width: 80 },
  { title: '行号', dataIndex: 'row_number', key: 'row_number', width: 72 },
  { title: '字段', dataIndex: 'field', key: 'field', width: 150 },
  { title: '说明', dataIndex: 'message', key: 'message' },
]

function handleOpenChange(nextOpen: boolean) {
  if (nextOpen) {
    emit('update:open', true)
    return
  }
  void workflow.requestClose()
}
</script>

<template>
  <a-modal
    :open="open"
    :width="width"
    :title="title"
    wrap-class-name="scene-import-modal-wrap"
    :closable="true"
    :footer="null"
    :mask-closable="true"
    @update:open="handleOpenChange"
  >
    <a-steps :current="workflow.step.value" size="small" class="import-steps">
      <a-step title="上传文件" description="下载模板并上传" />
      <a-step title="校验数据" :description="validateStepDescription" />
      <a-step title="写入数据" :description="commitStepDescription" />
    </a-steps>

    <div v-if="workflow.step.value === 0" class="import-upload-panel">
      <div class="import-upload-card">
        <div class="import-upload-title">1、下载 Excel 数据模板，填写信息</div>
        <div class="import-file-mark primary">
          <FileExcelTwoTone two-tone-color="#14804a" />
          <span>XLSX</span>
        </div>
        <a-button :loading="workflow.templateDownloading.value" @click="workflow.downloadTemplate">
          <template #icon><CloudDownloadOutlined /></template>
          下载模板
        </a-button>
      </div>
      <div class="import-upload-card" :class="{ selected: workflow.file.value }">
        <div class="import-upload-title">2、上传填写好的 Excel 文件</div>
        <div class="import-file-mark muted">
          <FileExcelTwoTone two-tone-color="#9cc7ad" />
          <span>XLSX</span>
        </div>
        <div v-if="workflow.file.value" class="import-upload-state">
          <strong>{{ workflow.file.value.name }}</strong>
          <span>文件已上传，点击下一步开始校验</span>
        </div>
        <a-upload accept=".xlsx" :before-upload="workflow.beforeUpload" :show-upload-list="false">
          <a-button>
            <template #icon><UploadOutlined /></template>
            {{ workflow.file.value ? '重新上传' : '上传文件' }}
          </a-button>
        </a-upload>
      </div>
    </div>

    <div v-else-if="workflow.step.value === 1" class="import-check-panel">
      <div class="import-ready-card compact" :class="workflow.resultClass.value">
        <span v-if="workflow.resultStatus.value" class="import-result-badge">{{ workflow.resultStatus.value }}</span>
        <LoadingOutlined v-if="workflow.validating.value" class="import-checking-icon" />
        <strong>{{ workflow.file.value?.name || uploadFallbackName }}</strong>
        <span>{{ workflow.summary.value }}</span>
        <div
          v-if="workflow.validationProgressVisible.value"
          class="import-validation-progress"
        >
          <div
            class="import-validation-progress-bar"
            :style="{ width: `${workflow.validationProgressPercent.value}%` }"
          />
        </div>
      </div>
    </div>

    <div v-else class="import-commit-panel">
      <div class="import-ready-card compact" :class="workflow.commitCardClass.value">
        <div class="import-status-row">
          <span class="import-result-badge">{{ workflow.commitStatus.value }}</span>
          <a-button
            v-if="workflow.commitStatusRefreshVisible.value"
            class="import-status-refresh-button"
            shape="circle"
            size="small"
            :loading="workflow.refreshingCommitStatus.value"
            title="刷新导入状态"
            @click="workflow.refreshCommitStatus"
          >
            <template #icon><SyncOutlined /></template>
          </a-button>
        </div>
        <LoadingOutlined
          v-if="workflow.commitActivityVisible.value"
          class="import-checking-icon import-commit-spinner"
          :class="{ paused: workflow.commitActivityPaused.value }"
        />
        <strong>{{ workflow.file.value?.name || uploadFallbackName }}</strong>
        <span>{{ workflow.commitSummary.value }}</span>
        <div
          v-if="workflow.commitProgressVisible.value"
          class="import-commit-progress"
        >
          <div class="import-commit-progress-bar" :style="{ width: `${workflow.commitProgressPercent.value}%` }" />
        </div>
      </div>
    </div>

    <div v-if="workflow.issues.value.length" class="import-issue-panel">
      <div class="import-issue-header">
        <div class="import-issue-heading">
          <div class="import-issue-title-row">
            <strong>校验提示信息</strong>
          </div>
          <span class="import-issue-summary">
            <span class="import-issue-summary-item total">总计 {{ workflow.issues.value.length }} 条</span>
            <span class="import-issue-summary-item error">错误 {{ workflow.errors.value.length }} 条</span>
            <span class="import-issue-summary-item warning">警告 {{ workflow.warnings.value.length }} 条</span>
          </span>
          <span class="import-issue-description">
            {{ workflow.errors.value.length ? '修正后请重新上传校验' : '以下提示不会阻断写入' }}
          </span>
        </div>
        <a-button
          class="import-issue-toggle"
          shape="circle"
          size="small"
          :title="workflow.issuesExpanded.value ? '收起明细' : '展开明细'"
          @click="workflow.toggleIssues"
        >
          <template #icon>
            <UpOutlined v-if="workflow.issuesExpanded.value" />
            <DownOutlined v-else />
          </template>
        </a-button>
      </div>
      <a-table
        v-if="workflow.issuesExpanded.value"
        :columns="issueColumns"
        :data-source="workflow.issues.value"
        :pagination="false"
        :row-key="workflow.issueRowKey"
        :scroll="{ y: 180 }"
        class="issue-table"
        size="small"
      >
        <template #bodyCell="{ column, record }">
          <a-tag
            v-if="column.key === 'issue_type'"
            :color="record.issue_type === 'error' ? 'error' : 'warning'"
          >
            {{ record.issue_type_label }}
          </a-tag>
        </template>
      </a-table>
    </div>

    <div class="import-footer-row">
      <a-button
        v-if="!workflow.committed.value"
        :loading="workflow.cancelLoading.value"
        :disabled="workflow.cancelDisabled.value"
        @click="workflow.requestCancel"
      >
        {{ workflow.cancelText.value }}
      </a-button>
      <a-button
        v-if="!workflow.committed.value && !workflow.transferControlVisible.value"
        :disabled="workflow.previousDisabled.value"
        @click="workflow.previousStep"
      >
        上一步
      </a-button>
      <a-button
        v-if="workflow.transferControlVisible.value"
        class="import-transfer-control-button"
        :loading="workflow.transferControlLoading.value"
        :disabled="workflow.transferControlDisabled.value"
        @click="workflow.pauseOrResumeImport"
      >
        {{ workflow.transferControlText.value }}
      </a-button>
      <a-button
        type="primary"
        :loading="workflow.primaryLoading.value"
        :disabled="workflow.primaryDisabled.value"
        @click="workflow.nextStep"
      >
        {{ workflow.primaryText.value }}
      </a-button>
    </div>
  </a-modal>
</template>
