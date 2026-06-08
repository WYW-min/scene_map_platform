import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'
import { useImportWorkflow } from '../../src/components/import-workflow/useImportWorkflow'
import type {
  ImportCommitOutcome,
  ImportJobDetail,
  ImportValidateResult,
} from '../../src/components/import-workflow/types'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  open: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

function makeWorkflow({
  projectId = 1,
  validateFile,
  commitImport = vi.fn(),
  pauseImport = vi.fn(),
  resetImport = vi.fn(),
  refreshImportStatus = vi.fn(),
  cancelImport = vi.fn(),
  onImported = vi.fn(),
  close = vi.fn(),
}: {
  projectId?: number
  validateFile: (
    projectId: number,
    file: File,
    onProgress: (detail: ImportJobDetail) => void,
  ) => Promise<ImportValidateResult>
  commitImport?: (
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
  onImported?: ReturnType<typeof vi.fn>
  close?: ReturnType<typeof vi.fn>
}) {
  return {
    workflow: useImportWorkflow({
      open: ref(true),
      projectId: ref(projectId),
      templateFileName: 'template.xlsx',
      missingProjectMessage: '请先选择当前项目',
      downloadTemplate: vi.fn(),
      validateFile,
      commitImport,
      pauseImport,
      resetImport,
      refreshImportStatus,
      cancelImport,
      onImported,
      close,
    }),
    commitImport,
    pauseImport,
    resetImport,
    refreshImportStatus,
    cancelImport,
    onImported,
    close,
  }
}

function uploadSampleFile(workflow: ReturnType<typeof useImportWorkflow>) {
  workflow.beforeUpload(new File(['sample'], 'rules.xlsx', { lastModified: 1 }))
  workflow.nextStep()
}

function makeImportJob(status: ImportJobDetail['status'], overrides: Partial<ImportJobDetail> = {}): ImportJobDetail {
  const labels: Record<ImportJobDetail['status'], string> = {
    validating: '校验中',
    validated: '校验通过',
    validation_rejected: '校验未通过',
    validation_error: '校验异常',
    running: '写入中',
    paused: '已中断',
    resetting: '取消写入中',
    succeeded: '写入成功',
    failed_retryable: '可重试失败',
    failed: '失败',
    cancelling: '取消中',
    cancelled: '已取消',
    expired: '已过期',
  }
  return {
    import_batch_id: 'batch-1',
    job_code: 'batch-1',
    import_type: 'standard_rule',
    import_type_label: '标准规则导入',
    project_id: 1,
    source_filename: 'rules.xlsx',
    status,
    status_label: labels[status],
    total_rows: 10,
    valid_rows: 10,
    processed_rows: status === 'paused' ? 4 : 0,
    succeeded_rows: 0,
    error_count: 0,
    warning_count: 0,
    progress_percent: status === 'paused' ? 40 : 0,
    message: labels[status],
    errors: [],
    warnings: [],
    summary: {
      total: 10,
      valid: 10,
      processed: status === 'paused' ? 4 : 0,
      succeeded: 0,
    },
    result_summary: {},
    ...overrides,
  }
}

function deferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve
    reject = promiseReject
  })
  return { promise, resolve, reject }
}

describe('useImportWorkflow', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('keeps validation issues typed and reuses the cached validation result for the same file', async () => {
    const validateFile = vi.fn(async () => ({
      valid: false,
      import_batch_id: null,
      errors: [{ row_number: 3, field: '规则项字段', message: '规则项字段不存在' }],
      warnings: [{ row_number: 5, field: '规则项连接关系', message: '最后一条规则项连接关系会被系统忽略' }],
      summary: { total: 5, valid: 4 },
    }))
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledOnce()
    expect(workflow.resultStatus.value).toBe('校验未通过')
    expect(workflow.summary.value).toBe('共 5 行，通过 4 行')
    expect(workflow.issues.value.map((item) => item.issue_type_label)).toEqual(['错误', '警告'])

    workflow.toggleIssues()
    expect(workflow.issuesExpanded.value).toBe(false)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledOnce()
    expect(workflow.issuesExpanded.value).toBe(false)
  })

  it.each([
    {
      status: 'validating' as const,
      resultStatus: '校验中',
      resultSummary: '共 10 行，已校验 0 行',
      primaryText: '校验数据',
      primaryLoading: true,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消校验',
      cancelDisabled: false,
      issueLabels: [],
      validationProgressVisible: true,
      validationProgressPercent: 0,
    },
    {
      status: 'validated' as const,
      resultStatus: '校验通过',
      resultSummary: '共 10 行，通过 10 行',
      primaryText: '下一步',
      primaryLoading: false,
      primaryDisabled: false,
      previousDisabled: false,
      cancelText: '取消',
      cancelDisabled: false,
      issueLabels: [],
      validationProgressVisible: false,
      validationProgressPercent: 0,
    },
    {
      status: 'validation_rejected' as const,
      resultStatus: '校验未通过',
      resultSummary: '共 10 行，通过 9 行',
      primaryText: '校验数据',
      primaryLoading: false,
      primaryDisabled: false,
      previousDisabled: false,
      cancelText: '取消',
      cancelDisabled: false,
      issueLabels: ['错误'],
      validationProgressVisible: false,
      validationProgressPercent: 0,
    },
    {
      status: 'validation_error' as const,
      resultStatus: '校验异常',
      resultSummary: '共 10 行，通过 0 行',
      primaryText: '校验数据',
      primaryLoading: false,
      primaryDisabled: false,
      previousDisabled: false,
      cancelText: '取消',
      cancelDisabled: false,
      issueLabels: ['错误'],
      validationProgressVisible: false,
      validationProgressPercent: 0,
    },
  ])('matches validation controls for $status import job', async (state) => {
    const pendingValidation = deferred<ImportValidateResult>()
    const errors = state.issueLabels.length
      ? [{ row_number: 2, field: '规则项字段', message: state.status === 'validation_error' ? '导入校验异常' : '规则项字段不存在' }]
      : []
    const validateFile = vi.fn(async (_projectId, _file, onProgress) => {
      onProgress(makeImportJob('validating'))
      if (state.status === 'validating') {
        return pendingValidation.promise
      }
      return {
        valid: state.status === 'validated',
        import_batch_id: state.status === 'validated' ? 'batch-1' : null,
        errors,
        warnings: [],
        summary: { total: 10, valid: state.status === 'validated' ? 10 : state.status === 'validation_rejected' ? 9 : 0 },
        job: makeImportJob(state.status, {
          errors,
          error_count: errors.length,
          total_rows: 10,
          valid_rows: state.status === 'validated' ? 10 : state.status === 'validation_rejected' ? 9 : 0,
          message: state.status === 'validation_error' ? '导入校验异常' : state.resultStatus,
        }),
      }
    })
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(workflow.resultStatus.value).toBe(state.resultStatus)
    expect(workflow.summary.value).toBe(state.resultSummary)
    expect(workflow.primaryText.value).toBe(state.primaryText)
    expect(workflow.primaryLoading.value).toBe(state.primaryLoading)
    expect(workflow.primaryDisabled.value).toBe(state.primaryDisabled)
    expect(workflow.previousDisabled.value).toBe(state.previousDisabled)
    expect(workflow.cancelText.value).toBe(state.cancelText)
    expect(workflow.cancelDisabled.value).toBe(state.cancelDisabled)
    expect(workflow.validationProgressVisible.value).toBe(state.validationProgressVisible)
    expect(workflow.validationProgressPercent.value).toBe(state.validationProgressPercent)
    expect(workflow.issues.value.map((item) => item.issue_type_label)).toEqual(state.issueLabels)

    pendingValidation.resolve({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated'),
    })
  })

  it('keeps validation progress indeterminate before total rows are known', async () => {
    const pendingValidation = deferred<ImportValidateResult>()
    const validateFile = vi.fn(async (_projectId, _file, onProgress) => {
      onProgress(makeImportJob('validating', {
        total_rows: 0,
        valid_rows: 0,
        processed_rows: 0,
        progress_percent: 0,
        message: '正在读取文件，请稍候',
        summary: { total: 0, valid: 0, processed: 0, succeeded: 0 },
      }))
      return pendingValidation.promise
    })
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(workflow.resultStatus.value).toBe('校验中')
    expect(workflow.summary.value).toBe('正在读取文件，请稍候')
    expect(workflow.validationProgressVisible.value).toBe(false)
    expect(workflow.validationProgressPercent.value).toBe(0)
  })

  it('shows real validation progress after total rows are known', async () => {
    const pendingValidation = deferred<ImportValidateResult>()
    const validateFile = vi.fn(async (_projectId, _file, onProgress) => {
      onProgress(makeImportJob('validating', {
        total_rows: 2000,
        valid_rows: 0,
        processed_rows: 840,
        progress_percent: 42,
        message: '正在校验数据，已校验 840 行',
        summary: { total: 2000, valid: 0, processed: 840, succeeded: 0 },
      }))
      return pendingValidation.promise
    })
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(workflow.summary.value).toBe('共 2000 行，已校验 840 行')
    expect(workflow.validationProgressVisible.value).toBe(true)
    expect(workflow.validationProgressPercent.value).toBe(42)
  })

  it('cancels validation and returns to the pending validation state', async () => {
    const pendingValidation = deferred<ImportValidateResult>()
    const validateFile = vi.fn(async (_projectId, _file, onProgress) => {
      onProgress(makeImportJob('validating'))
      return pendingValidation.promise
    })
    const { workflow, cancelImport } = makeWorkflow({
      validateFile,
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(workflow.resultStatus.value).toBe('校验中')
    expect(workflow.cancelText.value).toBe('取消校验')

    await workflow.requestCancel()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(workflow.resultStatus.value).toBe('待校验')
    expect(workflow.primaryText.value).toBe('校验数据')
    expect(workflow.primaryLoading.value).toBe(false)
    expect(workflow.batchId.value).toBe('')
    expect(workflow.validationJob.value).toBeNull()

    pendingValidation.resolve({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated'),
    })
    await flushPromises()

    expect(workflow.resultStatus.value).toBe('待校验')
    expect(workflow.batchId.value).toBe('')
  })

  it('can revalidate the same file after a validation exception', async () => {
    const validateFile = vi.fn(async () => {
      if (validateFile.mock.calls.length === 1) {
        return {
          valid: false,
          import_batch_id: null,
          errors: [{ row_number: 0, field: '导入任务', message: '导入校验异常，请稍后重试' }],
          warnings: [],
          summary: { total: 0, valid: 0 },
          job: makeImportJob('validation_error', {
            total_rows: 0,
            valid_rows: 0,
            error_count: 1,
            errors: [{ row_number: 0, field: '导入任务', message: '导入校验异常，请稍后重试' }],
            summary: { total: 0, valid: 0, processed: 0, succeeded: 0 },
          }),
        }
      }
      return {
        valid: true,
        import_batch_id: 'batch-1',
        errors: [],
        warnings: [],
        summary: { total: 10, valid: 10 },
        job: makeImportJob('validated'),
      }
    })
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(workflow.resultStatus.value).toBe('校验异常')
    expect(workflow.primaryText.value).toBe('校验数据')

    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledTimes(2)
    expect(workflow.resultStatus.value).toBe('校验通过')
    expect(workflow.batchId.value).toBe('batch-1')
  })

  it('can restart validation immediately after cancelling a running validation', async () => {
    const pendingValidation = deferred<ImportValidateResult>()
    const validateFile = vi.fn(async (_projectId, _file, onProgress) => {
      onProgress(makeImportJob('validating', { job_code: `batch-${validateFile.mock.calls.length}` }))
      if (validateFile.mock.calls.length === 1) {
        return pendingValidation.promise
      }
      return {
        valid: true,
        import_batch_id: 'batch-2',
        errors: [],
        warnings: [],
        summary: { total: 10, valid: 10 },
        job: makeImportJob('validated', { job_code: 'batch-2', import_batch_id: 'batch-2' }),
      }
    })
    const { workflow, cancelImport } = makeWorkflow({
      validateFile,
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    await workflow.requestCancel()
    workflow.nextStep()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(validateFile).toHaveBeenCalledTimes(2)
    expect(workflow.resultStatus.value).toBe('校验通过')
    expect(workflow.batchId.value).toBe('batch-2')

    pendingValidation.resolve({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated', { job_code: 'batch-1', import_batch_id: 'batch-1' }),
    })
    await flushPromises()

    expect(workflow.batchId.value).toBe('batch-2')
  })

  it('moves from validated import batch to commit result and closes after completion', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 2, valid: 2 },
    }))
    const { workflow, commitImport, onImported, close } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => ({ ok: true, summary: '共 2 行，已写入 1 条规则 / 2 条规则项' })),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()

    expect(workflow.step.value).toBe(2)
    expect(workflow.commitStatus.value).toBe('待写入')
    expect(workflow.commitSummary.value).toBe('共 2 行，已写入 0 行')

    workflow.nextStep()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 2, expect.any(Function))
    expect(workflow.commitStatus.value).toBe('已写入')
    expect(workflow.commitSummary.value).toBe('共 2 行，已写入 1 条规则 / 2 条规则项')
    expect(onImported).toHaveBeenCalledOnce()

    workflow.nextStep()
    expect(close).toHaveBeenCalledOnce()
  })

  it.each([
    {
      status: 'validated' as const,
      commitStatus: '待写入',
      primaryLoading: false,
      primaryDisabled: false,
      previousDisabled: false,
      cancelText: '取消',
      cancelDisabled: false,
      transferVisible: false,
      transferText: '继续写入',
      activityVisible: false,
      progressVisible: false,
      progressPercent: 0,
    },
    {
      status: 'running' as const,
      commitStatus: '写入中',
      primaryLoading: true,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消写入',
      cancelDisabled: false,
      transferVisible: true,
      transferText: '中断写入',
      activityVisible: true,
      progressVisible: true,
      progressPercent: 30,
    },
    {
      status: 'paused' as const,
      commitStatus: '已中断',
      primaryLoading: true,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消写入',
      cancelDisabled: false,
      transferVisible: true,
      transferText: '继续写入',
      activityVisible: true,
      progressVisible: true,
      progressPercent: 40,
    },
    {
      status: 'failed_retryable' as const,
      commitStatus: '可重试失败',
      primaryLoading: false,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消写入',
      cancelDisabled: false,
      transferVisible: true,
      transferText: '继续写入',
      activityVisible: false,
      progressVisible: true,
      progressPercent: 60,
    },
    {
      status: 'resetting' as const,
      commitStatus: '取消写入中',
      primaryLoading: true,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消写入',
      cancelDisabled: true,
      transferVisible: false,
      transferText: '继续写入',
      activityVisible: true,
      progressVisible: true,
      progressPercent: 50,
    },
    {
      status: 'cancelling' as const,
      commitStatus: '取消中',
      primaryLoading: true,
      primaryDisabled: true,
      previousDisabled: true,
      cancelText: '取消',
      cancelDisabled: true,
      transferVisible: false,
      transferText: '继续写入',
      activityVisible: true,
      progressVisible: true,
      progressPercent: 0,
    },
  ])('matches footer controls and commit card for $status import job', async (state) => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated'),
    }))
    const { workflow } = makeWorkflow({ validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob(state.status, {
      processed_rows: Math.round(state.progressPercent / 10),
      progress_percent: state.progressPercent,
      summary: {
        total: 10,
        valid: 10,
        processed: Math.round(state.progressPercent / 10),
        succeeded: 0,
      },
    })

    expect(workflow.commitStatus.value).toBe(state.commitStatus)
    expect(workflow.primaryLoading.value).toBe(state.primaryLoading)
    expect(workflow.primaryDisabled.value).toBe(state.primaryDisabled)
    expect(workflow.previousDisabled.value).toBe(state.previousDisabled)
    expect(workflow.cancelText.value).toBe(state.cancelText)
    expect(workflow.cancelDisabled.value).toBe(state.cancelDisabled)
    expect(workflow.transferControlVisible.value).toBe(state.transferVisible)
    expect(workflow.transferControlText.value).toBe(state.transferText)
    expect(workflow.commitActivityVisible.value).toBe(state.activityVisible)
    expect(workflow.commitProgressVisible.value).toBe(state.progressVisible)
    expect(workflow.commitProgressPercent.value).toBe(state.progressPercent)
  })

  it('keeps the primary write button loading while paused and resumes from the transfer control', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, commitImport, pauseImport } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => ({ ok: true, job: makeImportJob('succeeded') })),
      pauseImport: vi.fn(async () => makeImportJob('paused')),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('running')
    workflow.committing.value = true

    expect(workflow.transferControlVisible.value).toBe(true)
    expect(workflow.transferControlText.value).toBe('中断写入')
    expect(workflow.primaryText.value).toBe('写入数据')
    expect(workflow.primaryLoading.value).toBe(true)
    expect(workflow.primaryDisabled.value).toBe(true)

    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(pauseImport).toHaveBeenCalledWith('batch-1')
    expect(workflow.commitJob.value?.status).toBe('paused')
    expect(workflow.transferControlText.value).toBe('继续写入')
    expect(workflow.primaryLoading.value).toBe(true)
    expect(workflow.primaryDisabled.value).toBe(true)

    await new Promise((resolve) => window.setTimeout(resolve, 450))
    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 10, expect.any(Function))
  })

  it('allows interrupting again after resuming a paused import', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const pendingCommit = deferred<ImportCommitOutcome>()
    const { workflow, commitImport, pauseImport } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async (_batchId, _totalRows, onProgress) => {
        onProgress(makeImportJob('running'))
        return pendingCommit.promise
      }),
      pauseImport: vi.fn(async () => makeImportJob('paused')),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('paused')

    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 10, expect.any(Function))
    expect(workflow.commitJob.value?.status).toBe('running')
    expect(workflow.transferControlText.value).toBe('中断写入')

    await new Promise((resolve) => window.setTimeout(resolve, 450))
    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(pauseImport).toHaveBeenCalledWith('batch-1')
    pendingCommit.resolve({ ok: false, job: makeImportJob('paused') })
    await flushPromises()
  })

  it('resets the current write instead of closing the modal from the middle state', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, resetImport, cancelImport, close } = makeWorkflow({
      validateFile,
      resetImport: vi.fn(async (_batchId, onProgress) => {
        onProgress(makeImportJob('resetting'))
        return makeImportJob('validated')
      }),
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('running', { processed_rows: 5, progress_percent: 50 })
    workflow.committing.value = true

    expect(workflow.cancelText.value).toBe('取消写入')
    expect(workflow.primaryLoading.value).toBe(true)

    await workflow.requestCancel()
    await flushPromises()

    expect(resetImport).toHaveBeenCalledWith('batch-1', expect.any(Function))
    expect(cancelImport).not.toHaveBeenCalled()
    expect(close).not.toHaveBeenCalled()
    expect(workflow.commitJob.value?.status).toBe('validated')
    expect(workflow.commitStatus.value).toBe('待写入')
    expect(workflow.commitProgressPercent.value).toBe(0)
    expect(workflow.cancelText.value).toBe('取消')
    expect(workflow.primaryLoading.value).toBe(false)
    expect(workflow.primaryDisabled.value).toBe(false)
  })

  it('locks footer actions while the current write is resetting', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, resetImport } = makeWorkflow({
      validateFile,
      resetImport: vi.fn(async () => makeImportJob('resetting')),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('resetting', { processed_rows: 5, progress_percent: 50 })
    workflow.resettingWrite.value = true

    expect(workflow.cancelText.value).toBe('取消写入')
    expect(workflow.cancelLoading.value).toBe(true)
    expect(workflow.cancelDisabled.value).toBe(true)
    expect(workflow.previousDisabled.value).toBe(true)
    expect(workflow.primaryLoading.value).toBe(true)
    expect(workflow.primaryDisabled.value).toBe(true)

    await workflow.requestCancel()
    await workflow.previousStep()
    await flushPromises()

    expect(resetImport).not.toHaveBeenCalled()
    expect(workflow.step.value).toBe(2)
    expect(workflow.commitJob.value?.status).toBe('resetting')
  })

  it('cancels the whole import job when closing during a write', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, resetImport, cancelImport, close } = makeWorkflow({
      validateFile,
      resetImport: vi.fn(),
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('running', { processed_rows: 5, progress_percent: 50 })
    workflow.committing.value = true

    await workflow.requestClose()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(resetImport).not.toHaveBeenCalled()
    expect(close).toHaveBeenCalledOnce()
  })

  it('cancels and closes the whole import job from the pending write state', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated'),
    }))
    const { workflow, resetImport, cancelImport, close } = makeWorkflow({
      validateFile,
      resetImport: vi.fn(),
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()

    await workflow.requestCancel()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(resetImport).not.toHaveBeenCalled()
    expect(close).toHaveBeenCalledOnce()
  })

  it('resumes from a retryable write failure and reports non-retryable write failures', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, commitImport } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => ({
        ok: false,
        message: '导入任务写入失败',
        job: makeImportJob('failed'),
      })),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    workflow.commitJob.value = makeImportJob('failed_retryable')

    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 10, expect.any(Function))
    expect(workflow.commitJob.value?.status).toBe('failed')
    expect(workflow.committed.value).toBe(false)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'error',
      content: '导入任务写入失败',
      key: 'scene-map-feedback-import-workflow-commit',
      duration: undefined,
    })
  })

  it('turns a write polling exception into a read-only status fetch failure state', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
    }))
    const { workflow, commitImport, cancelImport, close, refreshImportStatus } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async (_batchId, _totalRows, onProgress) => {
        onProgress(makeImportJob('running', { processed_rows: 9, progress_percent: 90 }))
        throw new Error('temporary polling failure')
      }),
      refreshImportStatus: vi
        .fn()
        .mockRejectedValueOnce(new Error('still offline'))
        .mockResolvedValueOnce(makeImportJob('paused', { processed_rows: 9, progress_percent: 90 })),
      cancelImport: vi.fn(),
      close: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()

    await workflow.nextStep()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledTimes(1)
    expect(workflow.committed.value).toBe(false)
    expect(workflow.commitJob.value?.status).toBe('running')
    expect(workflow.commitStatusFetchFailed.value).toBe(true)
    expect(workflow.commitStatus.value).toBe('导入状态获取失败')
    expect(workflow.commitSummary.value).toBe('共 10 行，已处理 9 行')
    expect(workflow.commitCardClass.value.paused).toBe(true)
    expect(workflow.commitActivityPaused.value).toBe(true)
    expect(workflow.transferControlVisible.value).toBe(true)
    expect(workflow.transferControlText.value).toBe('继续写入')
    expect(workflow.transferControlDisabled.value).toBe(true)
    expect(workflow.cancelText.value).toBe('取消写入')
    expect(workflow.cancelDisabled.value).toBe(true)
    expect(workflow.primaryLoading.value).toBe(false)
    expect(workflow.primaryDisabled.value).toBe(true)
    expect(workflow.commitStatusRefreshVisible.value).toBe(true)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '导入状态获取失败，请点击刷新按钮重新获取',
      key: 'scene-map-feedback-import-workflow-commit',
      duration: undefined,
    })

    await workflow.requestCancel()
    expect(cancelImport).not.toHaveBeenCalled()
    await workflow.requestClose()
    expect(cancelImport).not.toHaveBeenCalled()
    expect(close).toHaveBeenCalledOnce()

    await workflow.refreshCommitStatus()
    await flushPromises()

    expect(refreshImportStatus).toHaveBeenCalledTimes(1)
    expect(workflow.commitStatusFetchFailed.value).toBe(true)
    expect(workflow.transferControlDisabled.value).toBe(true)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '导入状态获取失败，请点击刷新按钮重新获取',
      key: 'scene-map-feedback-import-workflow-commit-refresh',
      duration: undefined,
    })

    await new Promise((resolve) => window.setTimeout(resolve, 450))
    await workflow.refreshCommitStatus()
    await flushPromises()

    expect(refreshImportStatus).toHaveBeenCalledTimes(2)
    expect(workflow.commitJob.value?.status).toBe('paused')
    expect(workflow.commitStatusFetchFailed.value).toBe(false)
    expect(workflow.commitStatus.value).toBe('已中断')
    expect(workflow.transferControlVisible.value).toBe(true)
    expect(workflow.transferControlDisabled.value).toBe(false)
    expect(workflow.primaryDisabled.value).toBe(true)
  })

  it('keeps the pending write state when the backend is unreachable before write starts', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 10, valid: 10 },
      job: makeImportJob('validated'),
    }))
    const { workflow, commitImport } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => {
        throw new Error('backend unavailable before start')
      }),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()

    await workflow.nextStep()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 10, expect.any(Function))
    expect(workflow.commitJob.value?.status).toBe('validated')
    expect(workflow.commitStatusFetchFailed.value).toBe(false)
    expect(workflow.commitStatus.value).toBe('待写入')
    expect(workflow.commitStatusRefreshVisible.value).toBe(false)
    expect(workflow.transferControlVisible.value).toBe(false)
    expect(workflow.previousDisabled.value).toBe(false)
    expect(workflow.primaryDisabled.value).toBe(false)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'error',
      content: '无法连接服务，请检查网络后重试',
      key: 'scene-map-feedback-import-workflow-commit',
      duration: undefined,
    })
  })

  it('keeps the paused state when resuming cannot reach the backend before running', async () => {
    const validateFile = vi.fn()
    const { workflow, commitImport } = makeWorkflow({
      validateFile,
      commitImport: vi.fn(async () => {
        throw new Error('resume status unavailable')
      }),
    })

    workflow.batchId.value = 'batch-1'
    workflow.totalRows.value = 10
    workflow.step.value = 2
    workflow.commitJob.value = makeImportJob('paused', { processed_rows: 4, progress_percent: 40 })

    await workflow.pauseOrResumeImport()
    await flushPromises()

    expect(commitImport).toHaveBeenCalledWith('batch-1', 10, expect.any(Function))
    expect(workflow.commitJob.value?.status).toBe('paused')
    expect(workflow.commitStatusFetchFailed.value).toBe(false)
    expect(workflow.commitStatus.value).toBe('已中断')
    expect(workflow.transferControlVisible.value).toBe(true)
    expect(workflow.transferControlDisabled.value).toBe(false)
    expect(workflow.cancelDisabled.value).toBe(false)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'error',
      content: '无法连接服务，请检查网络后重试',
      key: 'scene-map-feedback-import-workflow-commit',
      duration: undefined,
    })
  })

  it('can revalidate after going back from a passed validation result', async () => {
    let validateCount = 0
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: `batch-${++validateCount}`,
      errors: [],
      warnings: [],
      summary: { total: 2, valid: 2 },
    }))
    const { workflow, cancelImport } = makeWorkflow({
      validateFile,
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).toHaveBeenCalledOnce()
    expect(workflow.batchId.value).toBe('batch-1')

    await workflow.previousStep()
    workflow.nextStep()
    expect(workflow.step.value).toBe(1)
    expect(workflow.primaryText.value).toBe('校验数据')
    expect(workflow.resultStatus.value).toBe('待校验')

    await new Promise((resolve) => window.setTimeout(resolve, 450))
    workflow.nextStep()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(validateFile).toHaveBeenCalledTimes(2)
    expect(workflow.batchId.value).toBe('batch-2')
  })

  it('can revalidate after going back from the pending write step', async () => {
    let validateCount = 0
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: `batch-${++validateCount}`,
      errors: [],
      warnings: [],
      summary: { total: 2, valid: 2 },
    }))
    const { workflow, cancelImport } = makeWorkflow({
      validateFile,
      cancelImport: vi.fn(),
    })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()
    workflow.nextStep()
    expect(workflow.step.value).toBe(2)

    await workflow.previousStep()
    expect(workflow.step.value).toBe(1)
    expect(workflow.primaryText.value).toBe('校验数据')
    expect(workflow.resultStatus.value).toBe('待校验')

    await new Promise((resolve) => window.setTimeout(resolve, 450))
    workflow.nextStep()
    await flushPromises()

    expect(cancelImport).toHaveBeenCalledWith('batch-1')
    expect(validateFile).toHaveBeenCalledTimes(2)
    expect(workflow.batchId.value).toBe('batch-2')
  })

  it('requires the current project before validation', async () => {
    const validateFile = vi.fn(async () => ({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 1, valid: 1 },
    }))
    const { workflow } = makeWorkflow({ projectId: 0, validateFile })

    uploadSampleFile(workflow)
    workflow.nextStep()
    await flushPromises()

    expect(validateFile).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '请先选择当前项目',
      key: 'scene-map-feedback-import-workflow-validate',
      duration: undefined,
    })
  })
})
