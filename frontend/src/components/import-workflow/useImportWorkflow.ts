import { computed, ref, watch, type Ref } from 'vue'
import { saveBlobAsFile } from '../../utils/downloadFile'
import { feedback } from '../../utils/feedback'
import { useActionGuard } from '../../utils/useActionGuard'
import type {
  ImportCommitOutcome,
  ImportIssue,
  ImportIssueRow,
  ImportJobDetail,
  ImportValidateResult,
} from './types'

export type ImportWorkflowOptions = {
  open: Readonly<Ref<boolean>>
  projectId: Readonly<Ref<number | undefined>>
  templateFileName: string
  missingProjectMessage: string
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
  const validationJob = ref<ImportJobDetail | null>(null)
  const commitJob = ref<ImportJobDetail | null>(null)
  const commitStatusFetchFailed = ref(false)
  const validating = ref(false)
  const validationCancelling = ref(false)
  const committing = ref(false)
  const transferToggling = ref(false)
  const resettingWrite = ref(false)
  const refreshingCommitStatus = ref(false)
  const cancelling = ref(false)
  const templateDownloading = ref(false)
  const issuesExpanded = ref(true)
  const validatedFileKey = ref('')
  const validationRunSeq = ref(0)
  const { runOnce } = useActionGuard()

  const busy = computed(
    () => validating.value
      || validationCancelling.value
      || committing.value
      || transferToggling.value
      || resettingWrite.value
      || cancelling.value,
  )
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
    if (validationCancelling.value) return '取消校验中'
    if (validating.value) return '校验中'
    if (validationJob.value?.status === 'validation_error') return '校验异常'
    if (errors.value.length || validationJob.value?.status === 'validation_rejected') return '校验未通过'
    if (batchId.value) return '校验通过'
    if (file.value) return step.value === 1 ? '待校验' : '已上传'
    return ''
  })
  const resultClass = computed(() => ({
    checking: validating.value || validationCancelling.value,
    failed: errors.value.length > 0
      || validationJob.value?.status === 'validation_rejected'
      || validationJob.value?.status === 'validation_error',
    passed: Boolean(batchId.value),
  }))
  const commitStatus = computed(() => {
    if (commitStatusFetchFailed.value) return '导入状态获取失败'
    if (cancelling.value) return '取消中'
    if (resettingWrite.value || commitJob.value?.status === 'resetting') return '取消写入中'
    if (committing.value) return '写入中'
    if (committed.value) return '已写入'
    if (commitJob.value?.status === 'validated') return '待写入'
    if (commitJob.value) return commitJob.value.status_label
    return '待写入'
  })
  const commitSummary = computed(() => {
    if (committed.value) return commitSummaryText.value
    if (commitJob.value?.status === 'validated') {
      return options.formatPendingCommitSummary?.(totalRows.value) ?? `共 ${totalRows.value} 行，已写入 0 行`
    }
    if (commitJob.value) {
      return options.formatCommitProgressSummary?.(commitJob.value, totalRows.value)
        ?? `共 ${totalRows.value} 行，已处理 ${commitJob.value.processed_rows} 行`
    }
    return options.formatPendingCommitSummary?.(totalRows.value) ?? `共 ${totalRows.value} 行，已写入 0 行`
  })
  const commitProgressPercent = computed(() => {
    if (commitJob.value?.status === 'validated') return 0
    return commitJob.value?.progress_percent ?? (committed.value ? 100 : 0)
  })
  const validationProgressVisible = computed(() => (
    step.value === 1
    && validating.value
    && validationJob.value?.status === 'validating'
    && validationJob.value.total_rows > 0
  ))
  const validationProgressPercent = computed(() => (
    validationProgressVisible.value ? validationJob.value?.progress_percent ?? 0 : 0
  ))
  const writeMiddleStatuses = ['running', 'paused', 'failed_retryable', 'resetting'] as const
  const isWriteMiddle = computed(() => (
    step.value === 2
    && !committed.value
    && writeMiddleStatuses.includes(commitJob.value?.status as (typeof writeMiddleStatuses)[number])
  ))
  const canResetWrite = computed(() => isWriteMiddle.value && Boolean(options.resetImport))
  const commitActivityVisible = computed(() => {
    const status = commitJob.value?.status
    return commitStatusFetchFailed.value
      || committing.value
      || resettingWrite.value
      || status === 'running'
      || status === 'paused'
      || status === 'resetting'
      || status === 'cancelling'
  })
  const commitActivityPaused = computed(() => commitStatusFetchFailed.value || commitJob.value?.status === 'paused')
  const commitCardClass = computed(() => ({
    checking: commitActivityVisible.value && !commitActivityPaused.value,
    passed: !commitActivityPaused.value,
    paused: commitActivityPaused.value,
    resetting: resettingWrite.value || commitJob.value?.status === 'resetting',
  }))
  const commitProgressVisible = computed(() => commitActivityVisible.value || commitProgressPercent.value > 0)
  const primaryText = computed(() => {
    if (step.value === 0) return '下一步'
    if (step.value === 1) return batchId.value && !errors.value.length ? '下一步' : '校验数据'
    if (committed.value) return '完成'
    return '写入数据'
  })
  const primaryLoading = computed(() => {
    if (step.value <= 1) return validating.value || validationCancelling.value
    if (commitStatusFetchFailed.value) return false
    const status = commitJob.value?.status
    return committing.value
      || transferToggling.value
      || resettingWrite.value
      || status === 'running'
      || status === 'paused'
      || status === 'resetting'
      || status === 'cancelling'
  })
  const primaryDisabled = computed(() => {
    if (step.value === 2 && !committed.value) {
      if (!batchId.value) return true
      if (commitStatusFetchFailed.value) return true
      if (['running', 'paused', 'failed_retryable', 'resetting', 'cancelling'].includes(commitJob.value?.status ?? '')) {
        return true
      }
    }
    if (busy.value) return true
    return step.value === 2 && !batchId.value && !committed.value
  })
  const transferControlVisible = computed(() => {
    if (step.value !== 2 || !batchId.value || committed.value) return false
    if (commitStatusFetchFailed.value) return true
    const status = commitJob.value?.status
    if (status === 'running') return Boolean(options.pauseImport)
    return status === 'paused' || status === 'failed_retryable'
  })
  const transferControlText = computed(() => {
    if (commitStatusFetchFailed.value) return '继续写入'
    return commitJob.value?.status === 'running' ? '中断写入' : '继续写入'
  })
  const transferControlDisabled = computed(
    () => commitStatusFetchFailed.value
      || validating.value
      || validationCancelling.value
      || cancelling.value
      || resettingWrite.value
      || transferToggling.value,
  )
  const transferControlLoading = computed(() => transferToggling.value)
  const previousDisabled = computed(() => {
    const status = commitJob.value?.status ?? ''
    return step.value === 0
      || commitStatusFetchFailed.value
      || validating.value
      || validationCancelling.value
      || committing.value
      || transferToggling.value
      || resettingWrite.value
      || cancelling.value
      || ['running', 'paused', 'failed_retryable', 'resetting', 'cancelling'].includes(status)
  })
  const canCancelValidation = computed(() => step.value === 1 && (validating.value || validationCancelling.value))
  const cancelText = computed(() => {
    if (canCancelValidation.value) return '取消校验'
    if (commitStatusFetchFailed.value) return '取消写入'
    return canResetWrite.value ? '取消写入' : '取消'
  })
  const cancelLoading = computed(() => {
    if (canCancelValidation.value) return validationCancelling.value
    return canResetWrite.value ? resettingWrite.value : cancelling.value
  })
  const cancelDisabled = computed(() => {
    const status = commitJob.value?.status ?? ''
    if (canCancelValidation.value) return validationCancelling.value
    if (commitStatusFetchFailed.value) return true
    return validating.value
      || validationCancelling.value
      || transferToggling.value
      || resettingWrite.value
      || cancelling.value
      || ['resetting', 'cancelling'].includes(status)
  })
  const commitStatusRefreshVisible = computed(() => (
    step.value === 2
    && Boolean(batchId.value)
    && !committed.value
    && commitStatusFetchFailed.value
  ))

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
    validationJob.value = null
    commitJob.value = null
    validating.value = false
    validationCancelling.value = false
    committing.value = false
    transferToggling.value = false
    resettingWrite.value = false
    refreshingCommitStatus.value = false
    cancelling.value = false
    issuesExpanded.value = true
    validatedFileKey.value = ''
    commitStatusFetchFailed.value = false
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
    validationJob.value = null
    commitJob.value = null
    commitStatusFetchFailed.value = false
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
    summary.value = '正在读取文件，请稍候'
    committed.value = false
    commitSummaryText.value = ''
    validationJob.value = null
    commitJob.value = null
    issuesExpanded.value = true
    const runSeq = ++validationRunSeq.value
    try {
      const data = await options.validateFile(options.projectId.value, file.value, (detail) => {
        if (runSeq !== validationRunSeq.value) return
        validationJob.value = detail
        summary.value = formatValidationProgressSummary(detail)
      })
      if (runSeq !== validationRunSeq.value) return
      validationJob.value = data.job ?? validationJob.value
      errors.value = data.errors
      warnings.value = data.warnings
      batchId.value = data.valid ? (data.import_batch_id ?? '') : ''
      commitJob.value = data.valid ? (data.job ?? null) : null
      validatedFileKey.value = data.job?.status === 'validation_error' || data.job?.status === 'cancelled'
        ? ''
        : fileKey
      totalRows.value = data.summary.total
      summary.value = `共 ${data.summary.total} 行，通过 ${data.summary.valid} 行`
      step.value = 1
      if (validationJob.value?.status === 'validation_error') {
        feedback.error(validationJob.value.message || '导入校验异常，请稍后重试', { scope: 'import-workflow-validate' })
      }
    } catch {
      if (runSeq !== validationRunSeq.value) return
      validatedFileKey.value = ''
      errors.value = [{ row_number: 0, field: '导入任务', message: '导入校验异常，请稍后重试' }]
      warnings.value = []
      batchId.value = ''
      commitJob.value = null
      summary.value = '导入校验异常，请稍后重试'
      feedback.error('导入校验异常，请稍后重试', { scope: 'import-workflow-validate' })
    } finally {
      if (runSeq === validationRunSeq.value) {
        validating.value = false
      }
    }
  }

  async function commitImport() {
    await runOnce('import-workflow-commit', async () => {
      if (busy.value) return
      if (!batchId.value) {
        feedback.warning('请先完成导入校验', { scope: 'import-workflow-commit' })
        return
      }
      commitStatusFetchFailed.value = false
      committing.value = true
      try {
        const outcome = await options.commitImport(batchId.value, totalRows.value, (detail) => {
          commitJob.value = detail
        })
        if (outcome.job) {
          commitJob.value = outcome.job
        }
        if (!outcome.ok) {
          if (outcome.job && ['paused', 'validated', 'resetting'].includes(outcome.job.status)) return
          feedback.error(outcome.message || '导入写入失败', { scope: 'import-workflow-commit' })
          return
        }
        completeCommit(outcome.job, outcome.summary)
      } catch {
        if (markCommitStatusFetchFailed()) {
          feedback.warning('导入状态获取失败，请点击刷新按钮重新获取', { scope: 'import-workflow-commit' })
        } else {
          feedback.error('无法连接服务，请检查网络后重试', { scope: 'import-workflow-commit' })
        }
      } finally {
        committing.value = false
      }
    })
  }

  async function pauseOrResumeImport() {
    await runOnce('import-workflow-transfer-control', async () => {
      if (!batchId.value || committed.value || validating.value || cancelling.value || transferToggling.value) return
      const status = commitJob.value?.status
      if (status === 'running') {
        if (!options.pauseImport) return
        transferToggling.value = true
        try {
          const detail = await options.pauseImport(batchId.value)
          if (detail) {
            commitJob.value = detail
          }
          committing.value = false
        } finally {
          transferToggling.value = false
        }
        return
      }
      if (status === 'paused' || status === 'failed_retryable') {
        void commitImport()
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

  async function previousStep() {
    if (previousDisabled.value) return
    if (batchId.value && !committed.value) {
      await cancelCurrentImport()
      clearValidationResult()
    }
    step.value = Math.max(0, step.value - 1)
  }

  async function requestCancel() {
    if (cancelDisabled.value) return
    if (canCancelValidation.value) {
      await cancelCurrentValidation()
      return
    }
    if (canResetWrite.value) {
      await resetCurrentWrite()
      return
    }
    await requestClose()
  }

  async function requestClose() {
    if (commitStatusFetchFailed.value) {
      options.close()
      return
    }
    if (batchId.value && !committed.value) {
      await cancelCurrentImport()
    }
    options.close()
  }

  async function refreshCommitStatus() {
    await runOnce('import-workflow-refresh-commit-status', async () => {
      if (!batchId.value || !commitStatusFetchFailed.value || refreshingCommitStatus.value) return
      if (!options.refreshImportStatus) return
      refreshingCommitStatus.value = true
      try {
        const detail = await options.refreshImportStatus(batchId.value)
        commitJob.value = detail
        commitStatusFetchFailed.value = false
        if (detail.status === 'succeeded') {
          completeCommit(detail)
          return
        }
        if (['running', 'cancelling', 'resetting'].includes(detail.status)) {
          refreshingCommitStatus.value = false
          void commitImport()
        }
      } catch {
        commitStatusFetchFailed.value = true
        feedback.warning('导入状态获取失败，请点击刷新按钮重新获取', { scope: 'import-workflow-commit-refresh' })
      } finally {
        refreshingCommitStatus.value = false
      }
    })
  }

  async function resetCurrentWrite() {
    if (!batchId.value || !options.resetImport || resettingWrite.value) return
    resettingWrite.value = true
    try {
      const detail = await options.resetImport(batchId.value, (nextDetail) => {
        commitJob.value = nextDetail
      })
      if (detail) {
        commitJob.value = detail
      }
    } finally {
      resettingWrite.value = false
      committing.value = false
      transferToggling.value = false
    }
  }

  async function cancelCurrentImport() {
    if (!batchId.value || !options.cancelImport || cancelling.value) return
    cancelling.value = true
    try {
      await options.cancelImport(batchId.value)
    } finally {
      cancelling.value = false
      committing.value = false
    }
  }

  async function cancelCurrentValidation() {
    validationRunSeq.value += 1
    validationCancelling.value = true
    const jobCode = validationJob.value?.job_code || validationJob.value?.import_batch_id || ''
    try {
      if (jobCode && options.cancelImport) {
        await options.cancelImport(jobCode)
      }
      clearValidationResult()
      summary.value = ''
    } finally {
      validating.value = false
      validationCancelling.value = false
    }
  }

  function clearValidationResult() {
    errors.value = []
    warnings.value = []
    batchId.value = ''
    summary.value = ''
    totalRows.value = 0
    committed.value = false
    commitSummaryText.value = ''
    validationJob.value = null
    commitJob.value = null
    commitStatusFetchFailed.value = false
    validatedFileKey.value = ''
    issuesExpanded.value = true
  }

  function toggleIssues() {
    issuesExpanded.value = !issuesExpanded.value
  }

  function currentFileKey() {
    if (!file.value) return ''
    return `${file.value.name}:${file.value.size}:${file.value.lastModified}`
  }

  function formatValidationProgressSummary(detail: ImportJobDetail) {
    if (detail.status === 'validating' && detail.total_rows > 0) {
      return `共 ${detail.total_rows} 行，已校验 ${detail.processed_rows} 行`
    }
    return detail.message || '正在读取文件，请稍候'
  }

  function markCommitStatusFetchFailed() {
    if (!commitJob.value || !['running', 'cancelling', 'resetting'].includes(commitJob.value.status)) {
      return false
    }
    commitStatusFetchFailed.value = true
    return true
  }

  function completeCommit(job?: ImportJobDetail, summary?: string) {
    if (job) {
      commitJob.value = job
    }
    committed.value = true
    commitStatusFetchFailed.value = false
    commitSummaryText.value = summary
      ?? (job ? options.formatCompletedCommitSummary?.(job, totalRows.value) : '')
      ?? `共 ${totalRows.value} 行，已写入 ${totalRows.value} 行`
    options.onImported()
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
    validationJob,
    commitJob,
    validating,
    validationCancelling,
    committing,
    transferToggling,
    resettingWrite,
    refreshingCommitStatus,
    cancelling,
    templateDownloading,
    issuesExpanded,
    busy,
    issues,
    resultStatus,
    resultClass,
    commitStatus,
    commitSummary,
    commitProgressPercent,
    validationProgressVisible,
    validationProgressPercent,
    isWriteMiddle,
    canResetWrite,
    canCancelValidation,
    commitStatusFetchFailed,
    commitStatusRefreshVisible,
    commitActivityVisible,
    commitActivityPaused,
    commitCardClass,
    commitProgressVisible,
    primaryText,
    primaryLoading,
    primaryDisabled,
    transferControlVisible,
    transferControlText,
    transferControlDisabled,
    transferControlLoading,
    previousDisabled,
    cancelText,
    cancelLoading,
    cancelDisabled,
    reset,
    beforeUpload,
    downloadTemplate,
    nextStep,
    previousStep,
    pauseOrResumeImport,
    requestCancel,
    requestClose,
    refreshCommitStatus,
    toggleIssues,
    issueRowKey,
  }
}
