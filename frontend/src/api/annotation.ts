import { apiGet, apiPost, type ApiResponse } from './client'

export type AnnotationBatchStatus =
  | 'unpublished'
  | 'in_progress'
  | 'annotation_completed'
  | 'rejected'
  | 'quality_completed'
  | 'closed'

export type AnnotationTaskStatus = 'unannotated' | 'annotated' | 'rejected'
export type AnnotationTaskSortField = 'task_code' | 'status' | 'current_handler'
export type AnnotationTaskSortOrder = 'asc' | 'desc'
export type AnnotationTaskScope = 'all' | 'mine'
export type AnnotationBatchScope = 'all' | 'mine'

export type AnnotationConditionPayload = {
  source_field_name: string
  field_type: string
  operator: string
  filter_value: string
  filter_value_end: string
  logic_relation: string
  sort_order: number
}

export type AnnotationBatchCreatePayload = {
  project_id: number
  batch_name: string
  description: string
  limit_count: number
  conditions: AnnotationConditionPayload[]
}

export type AnnotationSampleCountPayload = {
  project_id: number
  limit_count: number
  conditions: AnnotationConditionPayload[]
}

export type AnnotationBatchPublishAssignment = {
  target_user_id: string
  target_user_name: string
  assign_count: number
  conditions: AnnotationConditionPayload[]
}

export type AnnotationBatchPublishPayload = {
  assignments: AnnotationBatchPublishAssignment[]
}

export type AnnotationBatchAssignmentPreviewItem = {
  assignment_index: number
  target_user_id: string
  target_user_name: string
  expected_count: number
  matched_count: number
  assigned_count: number
  remaining_count: number
  insufficient: boolean
}

export type AnnotationBatchAssignmentPreview = {
  batch_id: number
  task_total: number
  assigned_count: number
  remaining_count: number
  default_assigned_count: number
  default_assignee_id: string
  default_assignee_name: string
  items: AnnotationBatchAssignmentPreviewItem[]
}

export type AnnotationBatchPublishResult = {
  status: string
  status_label: string
  assigned_count: number
  explicit_assigned_count: number
  default_assigned_count: number
  default_assignee_id: string
  default_assignee_name: string
  remaining_count: number
}

export type AnnotationTaskSavePayload = {
  task_version: number
  results: Array<{
    annotation_item_id: number
    result_option_id: number
    remark: string
  }>
}

export type AnnotationTaskTransferPayload = {
  task_version: number
  target_user_id: string
  target_user_name: string
}

export type AnnotationBatchTaskTransferPayload = {
  target_user_id: string
  target_user_name: string
  tasks: Array<{ task_id: number; task_version: number }>
}

export type AnnotationQualityPackagePayload = {
  count: number
  conditions: AnnotationConditionPayload[]
}

export type AnnotationQualityReviewPayload = {
  task_id: number
  decision: 'pass' | 'fail' | ''
}

export type AnnotationQualityPackageCount = {
  batch_id: number
  batch_code: string
  matched_count: number
  requested_count: number
  expected_count: number
}

export type AnnotationTaskResultRecord = {
  id: number
  annotation_item_id: number
  result_option_id: number
  result_code: string
  result_name: string
  annotation_item_label?: string
  annotated_by_id: string
  annotated_by: string
  annotated_at: string
  remark: string
}

export type AnnotationBatchListItem = {
  id: number
  batch_code: string
  batch_name: string
  project_id: number
  project_code: string
  project_name: string
  description: string
  status: AnnotationBatchStatus
  status_label: string
  task_total: number
  annotated_count: number
  progress: number
  my_task_total: number
  my_annotated_count: number
  my_progress: number
  reject_count?: number
  latest_reject_reason?: string
  annotator_count: number
  sample_condition_count: number
  sample_conditions: AnnotationCondition[]
  created_by_id: string
  created_by: string
  created_at: string
  updated_by_id: string
  updated_by: string
  updated_at: string
  published_at?: string | null
  completed_at?: string | null
  quality_completed_at?: string | null
  closed_at?: string | null
}

export type AnnotationBatchList = {
  items: AnnotationBatchListItem[]
  total: number
  status_options: Array<{ value: AnnotationBatchStatus; label: string }>
  created_by_options: Array<{ value: string; label: string }>
  updated_by_options: Array<{ value: string; label: string }>
}

export type AnnotationCondition = AnnotationConditionPayload & {
  id?: number
  field_label?: string
}

export type AnnotationBatchDetail = AnnotationBatchListItem & {
  conditions: AnnotationCondition[]
  task_summary: {
    total: number
    annotated: number
    unannotated: number
    rejected?: number
  }
}

export type AnnotationBatchAssignmentSummaryItem = {
  handler_id: string
  handler_name: string
  assigned_count: number
  annotated_count: number
  progress: number
}

export type AnnotationBatchAssignmentSummary = {
  batch_id: number
  batch_code: string
  batch_name: string
  task_total: number
  annotated_count: number
  progress: number
  my_task_total: number
  my_annotated_count: number
  my_progress: number
  items: AnnotationBatchAssignmentSummaryItem[]
}

export type AnnotationTaskListItem = {
  id: number
  task_code: string
  row_index: number
  current_handler_id: string
  current_handler: string
  status: AnnotationTaskStatus
  status_label: string
  task_version: number
  sample_snapshot: Record<string, unknown>
  prediction_result: string
  prediction_method: string
}

export type AnnotationQualityItem = AnnotationTaskListItem & {
  annotation_results: AnnotationTaskResultRecord[]
  quality_decision?: 'pass' | 'fail' | ''
  quality_decision_label?: string
}

export type AnnotationTaskList = {
  items: AnnotationTaskListItem[]
  total: number
  display_fields: Array<{
    id: number
    source_field_name: string
    field_type: string
    display_alias: string
    sort_order: number
  }>
}

export type AnnotationTaskDetail = AnnotationTaskListItem & {
  annotation_items: Array<{
    id: number
    source_field_name: string
    field_type: string
    item_alias: string
    sort_order: number
  }>
  result_options: Array<{
    id: number
    result_name: string
    result_code: string
    sort_order: number
  }>
  current_results: Array<{
    id: number
    annotation_item_id: number
    result_option_id: number
    result_code: string
    result_name: string
    annotated_by_id: string
    annotated_by: string
    annotated_at: string
    remark: string
  }>
}

export type AnnotationOverview = {
  metrics: {
    total_tasks: number
    annotated_tasks: number
    annotation_completion_rate: number
    recognition_accuracy: number
    prediction_effective_rate: number
    model_accuracy: number
    rule_accuracy: number
  }
  my_metrics: {
    assigned_tasks: number
    annotated_tasks: number
    pending_tasks: number
    completion_rate: number
    quality_pass_rate?: number | null
  }
  annotated_distribution: Record<string, number>
  batch_rankings: Array<{
    batch_id: number
    batch_code: string
    batch_name: string
    accuracy: number
    coverage: number
    progress: number
    task_total: number
    annotated_count: number
    pass_count: number
    group_accuracy?: Array<{
      group_value: string
      total: number
      passed: number
      accuracy: number
    }>
  }>
  group_field_name: string
  group_field_label: string
  group_accuracy: Array<{
    group_value: string
    total: number
    passed: number
    accuracy: number
  }>
  annotation_item_accuracy_by_batch: Array<{
    batch_id: number
    batch_code: string
    batch_name: string
    items: Array<{
      item_id: number
      source_field_name: string
      item_label: string
      total: number
      passed: number
      accuracy: number
    }>
  }>
  category_accuracy: Array<{
    level_2_name: string
    level_3_name: string
    total: number
    passed: number
    accuracy: number
  }>
  my_task_batches: Array<{
    index: number
    batch_id: number
    batch_code: string
    batch_name: string
    created_by: string
    created_at: string
    assigned_count: number
    annotated_count: number
    status: AnnotationBatchStatus
    status_label: string
    completion_rate: number
    quality_pass_rate?: number | null
  }>
  my_tasks: AnnotationBatchListItem[]
}

export type AnnotationBatchFilters = {
  projectId: number
  status?: string
  createdBy?: string
  updatedBy?: string
  keyword?: string
  scope?: AnnotationBatchScope
  page?: number
  pageSize?: number
}

export type AnnotationQualityPackage = {
  batch_id: number
  batch_code: string
  batch_status: AnnotationBatchStatus
  display_fields: Array<{
    id: number
    source_field_name: string
    field_type: string
    display_alias: string
    sort_order: number
  }>
  items: AnnotationQualityItem[]
  total: number
  quality_pass_rate: number
  reviewed_count?: number
  pass_count?: number
  fail_count?: number
}

export type AnnotationQualityDetail = AnnotationQualityPackage & {
  id: number
  quality_result: string
  quality_result_label: string
  reviewed_count: number
  pass_count: number
  fail_count: number
  remark: string
  operated_by_id: string
  operated_by: string
  operated_at: string
}

export async function fetchAnnotationOverview(projectId: number): Promise<AnnotationOverview> {
  const resp = await apiGet<AnnotationOverview>(`/api/v1/annotation/overview?project_id=${projectId}`)
  return resp.data
}

export async function fetchAnnotationBatches(filters: AnnotationBatchFilters): Promise<AnnotationBatchList> {
  const params = new URLSearchParams()
  params.set('project_id', String(filters.projectId))
  if (filters.status) params.set('status', filters.status)
  if (filters.createdBy) params.set('created_by', filters.createdBy)
  if (filters.updatedBy) params.set('updated_by', filters.updatedBy)
  if (filters.keyword) params.set('keyword', filters.keyword)
  if (filters.scope) params.set('scope', filters.scope)
  params.set('page', String(filters.page ?? 1))
  params.set('page_size', String(filters.pageSize ?? 10))
  const resp = await apiGet<AnnotationBatchList>(`/api/v1/annotation/batches?${params.toString()}`)
  return resp.data
}

export async function fetchAnnotationBatchDetail(batchId: number): Promise<AnnotationBatchDetail> {
  const resp = await apiGet<AnnotationBatchDetail>(`/api/v1/annotation/batches/${batchId}`)
  return resp.data
}

export async function fetchAnnotationBatchTasks(
  batchId: number,
  page = 1,
  pageSize = 20,
  sortField?: AnnotationTaskSortField,
  sortOrder?: AnnotationTaskSortOrder,
  scope?: AnnotationTaskScope,
): Promise<AnnotationTaskList> {
  const params = new URLSearchParams()
  params.set('page', String(page))
  params.set('page_size', String(pageSize))
  if (scope) params.set('scope', scope)
  if (sortField && sortOrder) {
    params.set('sort_field', sortField)
    params.set('sort_order', sortOrder)
  }
  const resp = await apiGet<AnnotationTaskList>(`/api/v1/annotation/batches/${batchId}/tasks?${params.toString()}`)
  return resp.data
}

export async function fetchAnnotationBatchAssignmentSummary(
  batchId: number,
): Promise<AnnotationBatchAssignmentSummary> {
  const resp = await apiGet<AnnotationBatchAssignmentSummary>(
    `/api/v1/annotation/batches/${batchId}/assignment-summary`,
  )
  return resp.data
}

export async function fetchAnnotationTaskDetail(taskId: number): Promise<AnnotationTaskDetail> {
  const resp = await apiGet<AnnotationTaskDetail>(`/api/v1/annotation/tasks/${taskId}`)
  return resp.data
}

export function countAnnotationSamples(payload: AnnotationSampleCountPayload): Promise<ApiResponse<{ count: number }>> {
  return apiPost<{ count: number }>('/api/v1/annotation/batches/sample-count', payload)
}

export function createAnnotationBatch(payload: AnnotationBatchCreatePayload): Promise<ApiResponse<AnnotationBatchDetail>> {
  return apiPost<AnnotationBatchDetail>('/api/v1/annotation/batches', payload)
}

export function publishAnnotationBatch(
  batchId: number,
  payload: AnnotationBatchPublishPayload,
): Promise<ApiResponse<AnnotationBatchPublishResult>> {
  return apiPost<AnnotationBatchPublishResult>(
    `/api/v1/annotation/batches/${batchId}/publish`,
    payload,
  )
}

export function previewAnnotationBatchAssignment(
  batchId: number,
  payload: AnnotationBatchPublishPayload,
): Promise<ApiResponse<AnnotationBatchAssignmentPreview>> {
  return apiPost<AnnotationBatchAssignmentPreview>(
    `/api/v1/annotation/batches/${batchId}/assignment-preview`,
    payload,
  )
}

export function closeAnnotationBatch(batchId: number): Promise<ApiResponse<{ status: string; status_label: string }>> {
  return apiPost<{ status: string; status_label: string }>(`/api/v1/annotation/batches/${batchId}/close`)
}

export function deleteAnnotationBatch(batchId: number): Promise<ApiResponse<{ deleted: boolean; delete_mode: string }>> {
  return apiPost<{ deleted: boolean; delete_mode: string }>(`/api/v1/annotation/batches/${batchId}/delete`)
}

export function completeAnnotationBatch(
  batchId: number,
): Promise<ApiResponse<{ batch_completed: boolean; status: string }>> {
  return apiPost<{ batch_completed: boolean; status: string }>(
    `/api/v1/annotation/batches/${batchId}/complete-annotation`,
  )
}

export function completeAnnotationAssignment(
  batchId: number,
): Promise<ApiResponse<{ batch_completed: boolean; status: string }>> {
  return apiPost<{ batch_completed: boolean; status: string }>(
    `/api/v1/annotation/batches/${batchId}/complete-assignment`,
  )
}

export function saveAnnotationTask(
  taskId: number,
  payload: AnnotationTaskSavePayload,
): Promise<ApiResponse<AnnotationTaskDetail>> {
  return apiPost<AnnotationTaskDetail>(`/api/v1/annotation/tasks/${taskId}/save-annotation`, payload)
}

export function transferAnnotationTask(
  taskId: number,
  payload: AnnotationTaskTransferPayload,
): Promise<ApiResponse<AnnotationTaskDetail>> {
  return apiPost<AnnotationTaskDetail>(`/api/v1/annotation/tasks/${taskId}/transfer`, payload)
}

export function transferAnnotationTasks(
  batchId: number,
  payload: AnnotationBatchTaskTransferPayload,
): Promise<ApiResponse<{ transferred_count: number }>> {
  return apiPost<{ transferred_count: number }>(`/api/v1/annotation/batches/${batchId}/tasks/transfer`, payload)
}

export function generateAnnotationQualityPackage(
  batchId: number,
  payload: AnnotationQualityPackagePayload,
): Promise<ApiResponse<AnnotationQualityPackage>> {
  return apiPost<AnnotationQualityPackage>(`/api/v1/annotation/batches/${batchId}/quality/package`, payload)
}

export function countAnnotationQualityPackage(
  batchId: number,
  payload: AnnotationQualityPackagePayload,
): Promise<ApiResponse<AnnotationQualityPackageCount>> {
  return apiPost<AnnotationQualityPackageCount>(
    `/api/v1/annotation/batches/${batchId}/quality/package-count`,
    payload,
  )
}

export async function fetchAnnotationQualityDetail(batchId: number): Promise<AnnotationQualityDetail> {
  const resp = await apiGet<AnnotationQualityDetail>(`/api/v1/annotation/batches/${batchId}/quality/detail`)
  if (resp.code !== 'OK') {
    throw new Error(resp.message)
  }
  return resp.data
}

export function saveAnnotationQuality(
  batchId: number,
  remark = '',
  reviews: AnnotationQualityReviewPayload[] = [],
): Promise<ApiResponse<{ status: string; status_label: string }>> {
  return apiPost<{ status: string; status_label: string }>(
    `/api/v1/annotation/batches/${batchId}/quality/save`,
    { remark, reviews },
  )
}

export function rejectAnnotationQuality(
  batchId: number,
  remark: string,
  reviews: AnnotationQualityReviewPayload[] = [],
): Promise<ApiResponse<{ status: string; status_label: string }>> {
  return apiPost<{ status: string; status_label: string }>(
    `/api/v1/annotation/batches/${batchId}/quality/reject`,
    { remark, reviews },
  )
}
