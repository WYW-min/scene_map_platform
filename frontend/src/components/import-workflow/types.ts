export type ImportIssue = {
  row_number: number
  field: string
  message: string
}

export type ImportValidateResult = {
  valid: boolean
  import_batch_id?: string | null
  errors: ImportIssue[]
  warnings: ImportIssue[]
  summary: {
    total: number
    valid: number
  }
  job?: ImportJobDetail | null
}

export type ImportJobStatus =
  | 'validating'
  | 'validation_rejected'
  | 'validation_error'
  | 'validated'
  | 'running'
  | 'paused'
  | 'resetting'
  | 'succeeded'
  | 'failed_retryable'
  | 'failed'
  | 'cancelling'
  | 'cancelled'
  | 'expired'

export type ImportJobDetail = {
  import_batch_id: string
  job_code: string
  import_type: string
  import_type_label: string
  project_id: number
  source_filename: string
  status: ImportJobStatus
  status_label: string
  total_rows: number
  valid_rows: number
  processed_rows: number
  succeeded_rows: number
  error_count: number
  warning_count: number
  progress_percent: number
  message: string
  errors: ImportIssue[]
  warnings: ImportIssue[]
  summary: {
    total: number
    valid: number
    processed: number
    succeeded: number
  }
  result_summary: Record<string, unknown>
}

export type ImportCommitOutcome = {
  ok: boolean
  message?: string
  summary?: string
  job?: ImportJobDetail
}

export type ImportIssueRow = ImportIssue & {
  issue_type: 'error' | 'warning'
  issue_type_label: string
}
