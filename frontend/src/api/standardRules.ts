import { apiGet, apiPatch, apiPost } from './client'
import {
  downloadImportTemplate,
  runImportValidationJob,
  runImportJob,
} from './importJobs'
import {
  ruleStatusOptions,
  ruleTypeOptions,
  type RuleStatus,
  type RuleType,
} from '../constants/enums'

export { ruleStatusOptions, ruleTypeOptions }
export type { RuleStatus, RuleType }

export type RuleCategoryPath = {
  project_id: number
  level_1_id: number
  level_1_name: string
  level_2_id: number
  level_2_name: string
  level_3_id: number
  level_3_name: string
  area: string
}

export type RuleFieldCandidate = {
  source_field_name: string
  field_type: string
  default_label: string
  field_kind: 'text' | 'numeric' | 'datetime' | 'boolean' | 'string' | 'decimal' | 'date' | 'bool' | string
  operators: string[]
}

export type StandardRuleItemPayload = {
  source_field_name: string
  field_type: string
  field_label: string
  operator: string
  compare_value: string
  compare_value_end: string
  weight: number
  logic_relation: 'and' | 'or' | ''
  remark: string
  sort_order: number
}

export type StandardRulePayload = {
  project_id: number
  tertiary_category_id: number
  rule_name: string
  rule_type: RuleType | string
  reference_text: string
  items: StandardRuleItemPayload[]
}

export type StandardRuleCreatePayload = StandardRulePayload & {
  publish: boolean
}

export type StandardRuleItem = StandardRuleItemPayload & {
  id?: number
  logic_relation_label: string
}

export type StandardRuleVersionSummary = {
  id: number
  version_no: number
  version_label: string
  item_count: number
  weight_total: number
  logic_expression: string
  edited_by_id: string
  edited_by: string
  edited_at: string
  items: StandardRuleItem[]
}

export type StandardRuleOperationHistory = {
  id: number
  operation_code: string
  operation_name: string
  operation_type: string
  actor_id: string
  actor_name: string
  created_at: string
}

export type StandardRuleListItem = {
  id: number
  rule_code: string
  project_id: number
  project_code: string
  project_name: string
  level_1_id: number
  level_1_name: string
  level_2_id: number
  level_2_name: string
  level_3_id: number
  level_3_name: string
  area: string
  rule_name: string
  rule_type: RuleType | string
  rule_type_label: string
  status: RuleStatus
  status_label: string
  current_version_id?: number
  current_version_label: string
  version_count: number
  last_edited_by_id: string
  last_edited_by: string
  last_edited_at: string
  item_count: number
  weight_total: number
  logic_expression: string
  reference_text: string
  created_by_id: string
  created_by: string
  created_at: string
  updated_by_id: string
  updated_by: string
  updated_at: string
  published_at?: string | null
  offline_at?: string | null
}

export type StandardRuleDetail = StandardRuleListItem & {
  current_items: StandardRuleItem[]
  versions: StandardRuleVersionSummary[]
  operation_history: StandardRuleOperationHistory[]
}

export type StandardRuleList = {
  items: StandardRuleListItem[]
  total: number
}

export type RuleStatusFilterOption = {
  status: RuleStatus
  status_label: string
}

export type StandardRuleFilterOptions = {
  rule_names: string[]
  created_by: string[]
  statuses: RuleStatusFilterOption[]
  category_paths: RuleCategoryPath[]
}

export type StandardRuleFilters = {
  projectId: number
  level1Id?: number
  level2Id?: number
  level3Id?: number
  area?: string
  status?: RuleStatus
  createdBy?: string
  keyword?: string
  page?: number
  pageSize?: number
}

export type StandardRuleImportRow = {
  project_id: number
  level_1_name: string
  level_2_name: string
  level_3_name: string
  rule_name: string
  rule_type: string
  item_order: number
  source_field_name: string
  operator: string
  compare_value: string
  weight: number
  logic_relation: string
  reference_text: string
  source_row_number?: number
}

export type ImportIssue = {
  row_number: number
  field: string
  message: string
}

export type StandardRuleImportValidateResult = {
  valid: boolean
  import_batch_id?: string
  errors: ImportIssue[]
  warnings: ImportIssue[]
  rows: StandardRuleImportRow[]
  summary: {
    total: number
    valid: number
  }
}

export type StandardRuleImportCommitResult = {
  created_rules: number
  created_items: number
  import_batch_id: string
}

export async function fetchRuleCategoryPaths(projectId: number): Promise<RuleCategoryPath[]> {
  const resp = await apiGet<RuleCategoryPath[]>(`/api/v1/rules/category-paths?project_id=${projectId}`)
  return resp.data
}

export async function fetchRuleFieldCandidates(projectId: number): Promise<RuleFieldCandidate[]> {
  const resp = await apiGet<RuleFieldCandidate[]>(`/api/v1/rules/field-candidates?project_id=${projectId}`)
  return resp.data
}

export async function fetchStandardRuleFilterOptions(projectId: number): Promise<StandardRuleFilterOptions> {
  const resp = await apiGet<StandardRuleFilterOptions>(`/api/v1/rules/filter-options?project_id=${projectId}`)
  return resp.data
}

export async function fetchStandardRules(filters: StandardRuleFilters): Promise<StandardRuleList> {
  const params = new URLSearchParams()
  params.set('project_id', String(filters.projectId))
  if (filters.level1Id) params.set('level_1_id', String(filters.level1Id))
  if (filters.level2Id) params.set('level_2_id', String(filters.level2Id))
  if (filters.level3Id) params.set('level_3_id', String(filters.level3Id))
  if (filters.area) params.set('area', filters.area)
  if (filters.status) params.set('status', filters.status)
  if (filters.createdBy) params.set('created_by', filters.createdBy)
  if (filters.keyword) params.set('keyword', filters.keyword)
  if (filters.page) params.set('page', String(filters.page))
  if (filters.pageSize) params.set('page_size', String(filters.pageSize))
  const query = params.toString()
  const resp = await apiGet<StandardRuleList>(`/api/v1/rules${query ? `?${query}` : ''}`)
  return resp.data
}

export async function fetchStandardRuleDetail(ruleId: number): Promise<StandardRuleDetail> {
  const resp = await apiGet<StandardRuleDetail>(`/api/v1/rules/${ruleId}`)
  return resp.data
}

export async function createStandardRule(payload: StandardRuleCreatePayload) {
  return apiPost<StandardRuleDetail>('/api/v1/rules', payload)
}

export async function updateStandardRule(ruleId: number, payload: StandardRulePayload) {
  return apiPatch<StandardRuleDetail>(`/api/v1/rules/${ruleId}`, payload)
}

export async function publishStandardRule(ruleId: number) {
  return apiPost<{ status: RuleStatus; status_label: string }>(`/api/v1/rules/${ruleId}/publish`)
}

export async function offlineStandardRule(ruleId: number) {
  return apiPost<{ status: RuleStatus; status_label: string }>(`/api/v1/rules/${ruleId}/offline`)
}

export async function deleteStandardRule(ruleId: number) {
  return apiPost<{ deleted: boolean; delete_mode: string }>(`/api/v1/rules/${ruleId}/delete`)
}

export async function downloadStandardRuleImportTemplate(): Promise<Blob> {
  return downloadImportTemplate('standard_rule')
}

export async function validateStandardRuleImportRows(projectId: number, rows: StandardRuleImportRow[]) {
  return apiPost<StandardRuleImportValidateResult>(`/api/v1/import-jobs/standard_rule/validate?project_id=${projectId}`, { rows })
}

export async function validateStandardRuleImportFile(
  projectId: number,
  file: File,
  onProgress?: Parameters<typeof runImportValidationJob>[3],
) {
  return runImportValidationJob('standard_rule', projectId, file, onProgress)
}

export async function commitStandardRuleImport(importBatchId: string) {
  const outcome = await runImportJob(importBatchId)
  return {
    code: outcome.ok ? 'OK' : 'IMPORT_JOB_FAILED',
    message: outcome.message || '',
    data: {
      created_rules: Number(outcome.job?.result_summary.created_rules || 0),
      created_items: Number(outcome.job?.result_summary.created_items || 0),
      import_batch_id: importBatchId,
    },
    request_id: '',
  }
}
