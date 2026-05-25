import { computed, ref, watch, type Ref } from 'vue'
import { saveBlobAsFile } from '../../utils/downloadFile'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import type { ImportCommitOutcome, ImportIssue, ImportIssueRow, ImportValidateResult } from './types'

export type ImportWorkflowOptions = {
  open: Readonly<Ref<boolean>>
  projectId: Readonly<Ref<number | undefined>>
  templateFileName: string
  missingProjectMessage: string
  downloadTemplate: () => Promise<Blob>
  validateFile: (projectId: number, file: File) => Promise<ImportValidateResult>
  commitImport: (batchId: string, totalRows: number) => Promise<ImportCommitOutcome>
  formatPendingCommitSummary?: (totalRows: number) => string
  onImported: () => void
  close: () => void
}

export function useImportWorkflow(options: ImportWorkflowOptions) {
  const step = ref(0)
  const file = ref<File | null>(null)
  const errors = ref<ImportIssue[]>([])
  const warnings = ref<ImportIssue[]>([])
  const batchId = ref('')
  const summary = ref('')
  const totalRows = ref(0)
  const committed = ref(false)
  const commitSummaryText = ref('')
  const validating = ref(false)
  const committing = ref(false)
  const templateDownloading = ref(false)
  const issuesExpanded = ref(true)
  const validatedFileKey = ref('')
  const { runOnce } = useActionGuard()

  const busy = computed(() => validating.value || committing.value)
  const issues = computed<ImportIssueRow[]>(() => [
    ...errors.value.map((item) => ({
      ...item,
      issue_type: 'error' as const,
      issue_type_label: '错误',
    })),
    ...warnings.value.map((item) => ({
      ...item,
      issue_type: 'warning' as const,
      issue_type_label: '警告',
    })),
  ])
  const resultStatus = computed(() => {
    if (validating.value) return '校验中'
    if (errors.value.length) return '校验失败'
    if (batchId.value) return '校验通过'
    if (file.value) return step.value === 1 ? '待校验' : '已上传'
    return ''
  })
  const resultClass = computed(() => ({
    checking: validating.value,
    failed: errors.value.length > 0,
    passed: Boolean(batchId.value),
  }))
  const commitStatus = computed(() => {
    if (committing.value) return '写入中'
    if (committed.value) return '已写入'
    return '待写入'
  })
  const commitSummary = computed(() => {
    if (committed.value) return commitSummaryText.value
    return options.formatPendingCommitSummary?.(totalRows.value) ?? `共 ${totalRows.value} 行，已写入 0 行`
  })
  const primaryText = computed(() => {
    if (step.value === 0) return '下一步'
    if (step.value === 1) return batchId.value && !errors.value.length ? '下一步' : '校验数据'
    if (committed.value) return '完成'
    return '写入数据'
  })
  const primaryDisabled = computed(() => {
    if (busy.value) return true
    return step.value === 2 && !batchId.value && !committed.value
  })

  watch(
    () => options.open.value,
    (open) => {
      if (open) reset()
    },
  )

  function reset() {
    step.value = 0
    file.value = null
    errors.value = []
    warnings.value = []
    batchId.value = ''
    summary.value = ''
    totalRows.value = 0
    committed.value = false
    commitSummaryText.value = ''
    validating.value = false
    committing.value = false
    issuesExpanded.value = true
    validatedFileKey.value = ''
  }

  function beforeUpload(nextFile: File) {
    if (!nextFile.name.toLowerCase().endsWith('.xlsx')) {
      feedback.warning('请上传 .xlsx 格式的 Excel 文件', { scope: 'import-workflow-upload' })
      return false
    }
    file.value = nextFile
    errors.value = []
    warnings.value = []
    batchId.value = ''
    summary.value = ''
    totalRows.value = 0
    committed.value = false
    commitSummaryText.value = ''
    issuesExpanded.value = true
    validatedFileKey.value = ''
    return false
  }

  async function downloadTemplate() {
    await runOnce('import-workflow-download-template', async () => {
      if (templateDownloading.value) return
      templateDownloading.value = true
      try {
        const blob = await options.downloadTemplate()
        saveBlobAsFile(blob, options.templateFileName)
      } catch {
        feedback.error('导入模板下载失败', { scope: 'import-workflow-download' })
      } finally {
        templateDownloading.value = false
      }
    })
  }

  async function validateImport() {
    await runOnce('import-workflow-validate', async () => {
      if (busy.value) return
      if (!options.projectId.value) {
        feedback.warning(options.missingProjectMessage, { scope: 'import-workflow-validate' })
        return
      }
      if (!file.value) {
        feedback.warning('请先上传文件', { scope: 'import-workflow-validate' })
        return
      }
      const fileKey = currentFileKey()
      if (validatedFileKey.value === fileKey) {
        return
      }
      validating.value = true
      errors.value = []
      warnings.value = []
      batchId.value = ''
      summary.value = '正在校验文件内容，请稍候'
      committed.value = false
      commitSummaryText.value = ''
      issuesExpanded.value = true
      try {
        const data = await options.validateFile(options.projectId.value, file.value)
        errors.value = data.errors
        warnings.value = data.warnings
        batchId.value = data.import_batch_id ?? ''
        validatedFileKey.value = fileKey
        totalRows.value = data.summary.total
        summary.value = `共 ${data.summary.total} 行，通过 ${data.summary.valid} 行`
        step.value = 1
      } finally {
        validating.value = false
      }
    })
  }

  async function commitImport() {
    await runOnce('import-workflow-commit', async () => {
      if (busy.value) return
      if (!batchId.value) {
        feedback.warning('请先完成导入校验', { scope: 'import-workflow-commit' })
        return
      }
      committing.value = true
      try {
        const outcome = await options.commitImport(batchId.value, totalRows.value)
        if (!outcome.ok) {
          feedback.error(outcome.message || '导入写入失败', { scope: 'import-workflow-commit' })
          return
        }
        committed.value = true
        commitSummaryText.value = outcome.summary ?? `共 ${totalRows.value} 行，已写入 ${totalRows.value} 行`
        options.onImported()
      } finally {
        committing.value = false
      }
    })
  }

  function nextStep() {
    if (step.value === 0) {
      if (!file.value) {
        feedback.warning('请先上传文件', { scope: 'import-workflow-next' })
        return
      }
      step.value = 1
      return
    }
    if (step.value === 1) {
      if (batchId.value && !errors.value.length) {
        step.value = 2
        return
      }
      void validateImport()
      return
    }
    if (committed.value) {
      options.close()
      return
    }
    void commitImport()
  }

  function previousStep() {
    step.value = Math.max(0, step.value - 1)
  }

  function toggleIssues() {
    issuesExpanded.value = !issuesExpanded.value
  }

  function currentFileKey() {
    if (!file.value) return ''
    return `${file.value.name}:${file.value.size}:${file.value.lastModified}`
  }

  function issueRowKey(record: ImportIssueRow) {
    return `${record.issue_type}-${record.row_number}-${record.field}-${record.message}`
  }

  return {
    step,
    file,
    errors,
    warnings,
    batchId,
    summary,
    totalRows,
    committed,
    validating,
    committing,
    templateDownloading,
    issuesExpanded,
    busy,
    issues,
    resultStatus,
    resultClass,
    commitStatus,
    commitSummary,
    primaryText,
    primaryDisabled,
    reset,
    beforeUpload,
    downloadTemplate,
    nextStep,
    previousStep,
    toggleIssues,
    issueRowKey,
  }
}
