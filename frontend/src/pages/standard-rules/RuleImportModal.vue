<script setup lang="ts">
import ImportWorkflowModal from '../../components/import-workflow/ImportWorkflowModal.vue'
import {
  downloadStandardRuleImportTemplate,
  validateStandardRuleImportFile,
} from '../../api/standardRules'
import { cancelImportJob, fetchImportJob, pauseImportJob, resetImportJobWrite, runImportJob } from '../../api/importJobs'
import type {
  ImportCommitOutcome,
  ImportJobDetail,
  ImportValidateResult,
} from '../../components/import-workflow/types'

defineProps<{
  open: boolean
  projectId?: number
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  imported: []
}>()

async function validateFile(
  projectId: number,
  file: File,
  onProgress: (detail: ImportJobDetail) => void,
): Promise<ImportValidateResult> {
  return validateStandardRuleImportFile(projectId, file, onProgress)
}

async function commitImport(
  batchId: string,
  _totalRows: number,
  onProgress: (detail: ImportJobDetail) => void,
): Promise<ImportCommitOutcome> {
  const outcome = await runImportJob(batchId, onProgress)
  return {
    ...outcome,
    summary: outcome.job ? formatCompletedCommitSummary(outcome.job) : outcome.summary,
  }
}

async function cancelImport(batchId: string) {
  await cancelImportJob(batchId)
}

async function pauseImport(batchId: string) {
  const resp = await pauseImportJob(batchId)
  return resp.data
}

async function resetImport(batchId: string, onProgress: (detail: ImportJobDetail) => void) {
  const resp = await resetImportJobWrite(batchId, onProgress)
  return resp.data
}

async function refreshImportStatus(batchId: string) {
  const resp = await fetchImportJob(batchId)
  return resp.data
}

function formatPendingCommitSummary(totalRows: number) {
  return `共 ${totalRows} 行，已写入 0 条规则`
}

function formatCommitProgressSummary(detail: ImportJobDetail) {
  return `共 ${detail.total_rows} 行，已处理 ${detail.processed_rows} 行`
}

function formatCompletedCommitSummary(detail: ImportJobDetail) {
  const createdRules = Number(detail.result_summary.created_rules || 0)
  const createdItems = Number(detail.result_summary.created_items || 0)
  return `共 ${detail.total_rows} 行，已写入 ${createdRules} 条规则 / ${createdItems} 条规则项`
}
</script>

<template>
  <ImportWorkflowModal
    :open="open"
    :project-id="projectId"
    title="批量导入标准规则"
    width="920px"
    template-file-name="standard_rule_import_template.xlsx"
    validate-step-description="检查规则和规则项"
    commit-step-description="创建未发布规则"
    missing-project-message="请先选择当前项目"
    :download-template="downloadStandardRuleImportTemplate"
    :validate-file="validateFile"
    :commit-import="commitImport"
    :pause-import="pauseImport"
    :reset-import="resetImport"
    :refresh-import-status="refreshImportStatus"
    :cancel-import="cancelImport"
    :format-pending-commit-summary="formatPendingCommitSummary"
    :format-commit-progress-summary="formatCommitProgressSummary"
    :format-completed-commit-summary="formatCompletedCommitSummary"
    @update:open="emit('update:open', $event)"
    @imported="emit('imported')"
  />
</template>
