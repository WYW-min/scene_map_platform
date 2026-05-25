<script setup lang="ts">
import ImportWorkflowModal from '../../components/import-workflow/ImportWorkflowModal.vue'
import {
  commitStandardRuleImport,
  downloadStandardRuleImportTemplate,
  validateStandardRuleImportFile,
} from '../../api/standardRules'
import type { ImportCommitOutcome, ImportValidateResult } from '../../components/import-workflow/types'

defineProps<{
  open: boolean
  projectId?: number
}>()

const emit = defineEmits<{
  'update:open': [value: boolean]
  imported: []
}>()

async function validateFile(projectId: number, file: File): Promise<ImportValidateResult> {
  const resp = await validateStandardRuleImportFile(projectId, file)
  return resp.data
}

async function commitImport(batchId: string, totalRows: number): Promise<ImportCommitOutcome> {
  const resp = await commitStandardRuleImport(batchId)
  if (resp.code !== 'OK') {
    return { ok: false, message: resp.message }
  }
  return {
    ok: true,
    summary: `共 ${totalRows} 行，已写入 ${resp.data.created_rules} 条规则 / ${resp.data.created_items} 条规则项`,
  }
}

function formatPendingCommitSummary(totalRows: number) {
  return `共 ${totalRows} 行，已写入 0 条规则`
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
    :format-pending-commit-summary="formatPendingCommitSummary"
    @update:open="emit('update:open', $event)"
    @imported="emit('imported')"
  />
</template>
