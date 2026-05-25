<script setup lang="ts">
import ImportWorkflowModal from '../../components/import-workflow/ImportWorkflowModal.vue'
import {
  commitSceneCategoryImport,
  downloadSceneCategoryImportTemplate,
  validateSceneCategoryImportFile,
} from '../../api/sceneCategories'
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
  const resp = await validateSceneCategoryImportFile(projectId, file)
  return resp.data
}

async function commitImport(batchId: string, totalRows: number): Promise<ImportCommitOutcome> {
  const resp = await commitSceneCategoryImport(batchId)
  if (resp.code !== 'OK') {
    return { ok: false, message: resp.message }
  }
  return {
    ok: true,
    summary: `共 ${totalRows} 行，已写入 ${resp.data.created} 行`,
  }
}
</script>

<template>
  <ImportWorkflowModal
    :open="open"
    :project-id="projectId"
    title="批量导入场景分类"
    width="920px"
    template-file-name="scene_category_import_template.xlsx"
    validate-step-description="检查格式与必填项"
    commit-step-description="导入至当前项目场景分类"
    missing-project-message="请先选择当前项目"
    :download-template="downloadSceneCategoryImportTemplate"
    :validate-file="validateFile"
    :commit-import="commitImport"
    @update:open="emit('update:open', $event)"
    @imported="emit('imported')"
  />
</template>
