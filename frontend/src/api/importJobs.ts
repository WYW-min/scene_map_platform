import { apiDownloadBlob, apiGet, apiPost, apiPostForm, type ApiResponse } from './client'
import type {
  ImportCommitOutcome,
  ImportJobDetail,
  ImportValidateResult,
} from '../components/import-workflow/types'

export type ImportType = 'scene_category' | 'standard_rule'

const POLL_INTERVAL_MS = 400
const POLL_RETRY_LIMIT = 3
const POLL_RETRY_DELAY_MS = 800

const ACTIVE_WRITE_STATUSES: ImportJobDetail['status'][] = ['running', 'cancelling', 'resetting']

export async function downloadImportTemplate(importType: ImportType): Promise<Blob> {
  return apiDownloadBlob(`/api/v1/import-jobs/${importType}/template`)
}

export async function validateImportFile(importType: ImportType, projectId: number, file: File) {
  const body = new FormData()
  body.append('file', file)
  return apiPostForm<ImportValidateResult>(
    `/api/v1/import-jobs/${importType}/validate?project_id=${projectId}`,
    body,
  )
}

export async function runImportValidationJob(
  importType: ImportType,
  projectId: number,
  file: File,
  onProgress?: (detail: ImportJobDetail) => void,
): Promise<ImportValidateResult> {
  const body = new FormData()
  body.append('file', file)
  const startResp = await apiPostForm<ImportJobDetail>(
    `/api/v1/import-jobs/${importType}/validate-job?project_id=${projectId}`,
    body,
  )
  let latest = startResp.data
  onProgress?.(latest)
  while (['validating', 'cancelling'].includes(latest.status)) {
    await sleep(POLL_INTERVAL_MS)
    latest = await fetchImportJobDetailWithRetry(latest.job_code)
    onProgress?.(latest)
  }
  return validateResultFromJob(latest)
}

export async function startImportJob(jobCode: string) {
  return apiPost<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}/start`)
}

export async function resumeImportJob(jobCode: string) {
  return apiPost<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}/resume`)
}

export async function pauseImportJob(jobCode: string) {
  return apiPost<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}/pause`)
}

export async function resetImportJobWrite(
  jobCode: string,
  onProgress?: (detail: ImportJobDetail) => void,
): Promise<ApiResponse<ImportJobDetail>> {
  const resetResp = await apiPost<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}/reset`)
  if (resetResp.code !== 'OK') {
    return resetResp
  }
  let latest = resetResp.data
  onProgress?.(latest)
  while (latest.status === 'resetting') {
    await sleep(POLL_INTERVAL_MS)
    latest = await fetchImportJobDetailWithRetry(jobCode)
    onProgress?.(latest)
  }
  return { ...resetResp, data: latest }
}

export async function cancelImportJob(jobCode: string) {
  return apiPost<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}/cancel`)
}

export async function fetchImportJob(jobCode: string) {
  return apiGet<ImportJobDetail>(`/api/v1/import-jobs/${jobCode}`)
}

export async function runImportJob(
  jobCode: string,
  onProgress?: (detail: ImportJobDetail) => void,
): Promise<ImportCommitOutcome> {
  const current = await fetchImportJob(jobCode)
  let latest = current.data
  if (latest.status === 'succeeded') {
    onProgress?.(latest)
    return { ok: true, job: latest }
  }
  if (['failed', 'cancelled', 'expired', 'validation_rejected', 'validation_error'].includes(latest.status)) {
    onProgress?.(latest)
    return { ok: false, message: latest.message || latest.status_label, job: latest }
  }
  if (latest.status === 'paused' || latest.status === 'failed_retryable') {
    const resumeResp = await resumeImportJob(jobCode)
    if (resumeResp.code !== 'OK') {
      return { ok: false, message: resumeResp.message, job: resumeResp.data }
    }
    latest = resumeResp.data
  } else if (latest.status === 'validated') {
    const startResp = await startImportJob(jobCode)
    if (startResp.code !== 'OK') {
      return { ok: false, message: startResp.message, job: startResp.data }
    }
    latest = startResp.data
  }
  onProgress?.(latest)
  while (ACTIVE_WRITE_STATUSES.includes(latest.status)) {
    await sleep(POLL_INTERVAL_MS)
    latest = await fetchImportJobDetailWithRetry(jobCode)
    onProgress?.(latest)
  }
  if (latest.status !== 'succeeded') {
    return { ok: false, message: latest.message || latest.status_label, job: latest }
  }
  return { ok: true, job: latest }
}

function sleep(ms: number) {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

async function fetchImportJobDetailWithRetry(jobCode: string): Promise<ImportJobDetail> {
  let lastError: unknown
  for (let attempt = 0; attempt <= POLL_RETRY_LIMIT; attempt += 1) {
    try {
      const detailResp = await fetchImportJob(jobCode)
      return detailResp.data
    } catch (error) {
      lastError = error
      if (attempt < POLL_RETRY_LIMIT) {
        await sleep(POLL_RETRY_DELAY_MS)
      }
    }
  }
  throw lastError
}

function validateResultFromJob(job: ImportJobDetail): ImportValidateResult {
  const valid = job.status === 'validated'
  return {
    valid,
    import_batch_id: valid ? job.job_code : null,
    errors: job.errors,
    warnings: job.warnings,
    summary: {
      total: job.total_rows,
      valid: job.valid_rows,
    },
    job,
  }
}
