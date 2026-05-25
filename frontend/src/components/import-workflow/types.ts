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
}

export type ImportCommitOutcome = {
  ok: boolean
  message?: string
  summary?: string
}

export type ImportIssueRow = ImportIssue & {
  issue_type: 'error' | 'warning'
  issue_type_label: string
}
