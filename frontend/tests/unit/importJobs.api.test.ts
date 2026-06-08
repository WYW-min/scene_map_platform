import { afterEach, describe, expect, it, vi } from 'vitest'
import { runImportJob } from '../../src/api/importJobs'
import type { ImportJobDetail } from '../../src/components/import-workflow/types'

function makeJob(status: ImportJobDetail['status'], overrides: Partial<ImportJobDetail> = {}): ImportJobDetail {
  const labels: Record<ImportJobDetail['status'], string> = {
    validating: '校验中',
    validation_rejected: '校验未通过',
    validation_error: '校验异常',
    validated: '校验通过',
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
    source_filename: 'standard_rules.xlsx',
    status,
    status_label: labels[status],
    total_rows: 1000,
    valid_rows: 1000,
    processed_rows: status === 'succeeded' ? 1000 : 949,
    succeeded_rows: status === 'succeeded' ? 1000 : 0,
    error_count: 0,
    warning_count: 0,
    progress_percent: status === 'succeeded' ? 100 : 94,
    message: labels[status],
    errors: [],
    warnings: [],
    summary: {
      total: 1000,
      valid: 1000,
      processed: status === 'succeeded' ? 1000 : 949,
      succeeded: status === 'succeeded' ? 1000 : 0,
    },
    result_summary: {},
    ...overrides,
  }
}

function apiResponse<T>(data: T) {
  return {
    json: vi.fn().mockResolvedValue({
      code: 'OK',
      message: 'success',
      data,
      request_id: 'test-request',
    }),
  }
}

function useImmediateTimers() {
  vi.spyOn(window, 'setTimeout').mockImplementation((handler: TimerHandler) => {
    if (typeof handler === 'function') {
      handler()
    }
    return 0
  })
}

describe('import jobs api client', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('returns success immediately when the import job already succeeded', async () => {
    const fetchMock = vi.fn().mockResolvedValue(apiResponse(makeJob('succeeded')))
    vi.stubGlobal('fetch', fetchMock)
    const onProgress = vi.fn()

    const outcome = await runImportJob('batch-1', onProgress)

    expect(outcome.ok).toBe(true)
    expect(outcome.job?.status).toBe('succeeded')
    expect(onProgress).toHaveBeenCalledWith(expect.objectContaining({ status: 'succeeded' }))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0][0])).toBe('/api/v1/import-jobs/batch-1')
  })

  it('continues polling a running import job without restarting it', async () => {
    useImmediateTimers()
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(apiResponse(makeJob('running')))
      .mockResolvedValueOnce(apiResponse(makeJob('succeeded')))
    vi.stubGlobal('fetch', fetchMock)
    const onProgress = vi.fn()

    const outcome = await runImportJob('batch-1', onProgress)

    expect(outcome.ok).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls.map((call) => String(call[0]))).not.toContain(
      '/api/v1/import-jobs/batch-1/start',
    )
    expect(onProgress.mock.calls.map((call) => call[0].status)).toEqual(['running', 'succeeded'])
  })

  it('retries a transient detail polling failure and observes the final success state', async () => {
    useImmediateTimers()
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(apiResponse(makeJob('validated', { processed_rows: 0, progress_percent: 0 })))
      .mockResolvedValueOnce(apiResponse(makeJob('running')))
      .mockRejectedValueOnce(new TypeError('temporary network failure'))
      .mockResolvedValueOnce(apiResponse(makeJob('succeeded')))
    vi.stubGlobal('fetch', fetchMock)
    const onProgress = vi.fn()

    const outcome = await runImportJob('batch-1', onProgress)

    expect(outcome.ok).toBe(true)
    expect(outcome.job?.status).toBe('succeeded')
    expect(fetchMock).toHaveBeenCalledTimes(4)
    expect(onProgress.mock.calls.map((call) => call[0].status)).toEqual(['running', 'succeeded'])
  })
})
