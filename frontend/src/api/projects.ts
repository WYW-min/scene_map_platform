import { apiGet, apiPatch, apiPost, type ApiResponse } from './client'
import type { AnnotationConditionPayload } from './annotation'
import type { ProjectStatus } from '../constants/enums'

export type { ProjectStatus }

export type DataSourceOption = {
  connection_code: string
  source_name: string
  source_identifier: string
  description: string
}

export type DataSourceField = {
  source_field_name: string
  field_type: string
  default_label: string
}

export type ApplicationUserOption = {
  provider: string
  external_uid: string
  username: string
  display_name: string
  title: string
  department_name: string[]
  avatar: string
  email: string
  phone: string
  dingtalk_id: string
  beisen_user_id: string
  beisen_job_number: string
}

export type ProjectDataSourcePayload = {
  connection_code: string
  source_name: string
  source_identifier: string
  description: string
}

export type ProjectDisplayFieldPayload = {
  source_field_name: string
  field_type: string
  display_alias: string
  sort_order: number
}

export type AnnotationItemPayload = {
  source_field_name: string
  field_type: string
  item_alias: string
  sort_order: number
}

export type AnnotationResultOptionPayload = {
  result_name: string
  result_code?: string
  sort_order: number
}

export type ProjectDataDisplayConfigPayload = {
  display_modules: string[]
  positive_result_codes: string[]
  coverage_conditions: AnnotationConditionPayload[]
}

export type ProjectSavePayload = {
  project_name: string
  owner_id: string
  owner_name: string
  start_date: string
  end_date: string
  description: string
  data_display_config: ProjectDataDisplayConfigPayload
  data_source: ProjectDataSourcePayload
  display_fields: ProjectDisplayFieldPayload[]
  annotation_items: AnnotationItemPayload[]
  result_options: AnnotationResultOptionPayload[]
}

export type ProjectListItem = {
  id: number
  project_code: string
  project_name: string
  owner_id: string
  owner_name: string
  start_date: string
  end_date: string
  description: string
  data_display_config: ProjectDataDisplayConfig
  status: ProjectStatus
  status_label: string
  data_source_name: string | null
  data_source_identifier: string | null
  display_field_count: number
  annotation_item_count: number
  result_option_count: number
  created_by_id: string
  created_by: string
  created_at: string
  updated_by_id: string
  updated_by: string
  updated_at: string
}

export type ProjectDataSource = {
  id: number
  connection_code: string
  source_name: string
  source_identifier: string
  description: string
}

export type ProjectDisplayField = {
  id: number
  source_field_name: string
  field_type: string
  display_alias: string
  sort_order: number
}

export type AnnotationItem = {
  id: number
  source_field_name: string
  field_type: string
  item_alias: string
  sort_order: number
}

export type AnnotationResultOption = {
  id: number
  result_name: string
  result_code: string
  sort_order: number
}

export type ProjectCoverageCondition = AnnotationConditionPayload & {
  id?: number | null
  field_label?: string
}

export type ProjectDataDisplayConfig = {
  display_modules: string[]
  positive_result_codes: string[]
  coverage_conditions: ProjectCoverageCondition[]
}

export type ProjectDetail = ProjectListItem & {
  data_source: ProjectDataSource
  display_fields: ProjectDisplayField[]
  annotation_items: AnnotationItem[]
  result_options: AnnotationResultOption[]
}

export type ProjectList = {
  items: ProjectListItem[]
  total: number
}

export type ProjectOption = {
  id: number
  name: string
  project_code: string
  owner_name: string
  status: string
}

export type ProjectListFilters = {
  projectName?: string
  ownerName?: string
  createdBy?: string
  status?: ProjectStatus
  page?: number
  pageSize?: number
}

function appendParam(params: URLSearchParams, key: string, value: unknown) {
  if (value === undefined || value === null || value === '') return
  params.set(key, String(value))
}

export async function fetchProjects(filters: ProjectListFilters): Promise<ProjectList> {
  const params = new URLSearchParams()
  appendParam(params, 'project_name', filters.projectName?.trim())
  appendParam(params, 'owner_name', filters.ownerName?.trim())
  appendParam(params, 'created_by', filters.createdBy?.trim())
  appendParam(params, 'status', filters.status)
  appendParam(params, 'page', filters.page ?? 1)
  appendParam(params, 'page_size', filters.pageSize ?? 12)
  const query = params.toString()
  const resp = await apiGet<ProjectList>(`/api/v1/projects${query ? `?${query}` : ''}`)
  return resp.data
}

export async function fetchProjectDetail(projectId: number): Promise<ProjectDetail> {
  const resp = await apiGet<ProjectDetail>(`/api/v1/projects/${projectId}`)
  return resp.data
}

export async function fetchDataSources(): Promise<DataSourceOption[]> {
  const resp = await apiGet<DataSourceOption[]>('/api/v1/projects/data-sources')
  return resp.data
}

export async function fetchProjectOwners(): Promise<ApplicationUserOption[]> {
  const resp = await apiGet<ApplicationUserOption[]>('/api/v1/projects/owners')
  return resp.data
}

export async function fetchProjectOptions(): Promise<ProjectOption[]> {
  const resp = await apiGet<ProjectOption[]>('/api/v1/projects/options')
  return resp.data
}

export async function fetchDataSourceFields(
  sourceIdentifier: string,
  connectionCode?: string,
): Promise<DataSourceField[]> {
  const params = new URLSearchParams()
  appendParam(params, 'source_identifier', sourceIdentifier)
  appendParam(params, 'connection_code', connectionCode)
  const resp = await apiGet<DataSourceField[]>(
    `/api/v1/projects/data-source-fields?${params.toString()}`,
  )
  return resp.data
}

export async function fetchProjectDataSourceFields(projectId: number): Promise<DataSourceField[]> {
  const resp = await apiGet<DataSourceField[]>(`/api/v1/projects/${projectId}/data-source/fields`)
  return resp.data
}

export function createProject(payload: ProjectSavePayload): Promise<ApiResponse<ProjectDetail>> {
  return apiPost<ProjectDetail>('/api/v1/projects', payload)
}

export function updateProject(
  projectId: number,
  payload: ProjectSavePayload,
): Promise<ApiResponse<ProjectDetail>> {
  return apiPatch<ProjectDetail>(`/api/v1/projects/${projectId}`, payload)
}

export function enableProject(projectId: number): Promise<ApiResponse<{ status: string; status_label: string }>> {
  return apiPost<{ status: string; status_label: string }>(`/api/v1/projects/${projectId}/enable`)
}

export function disableProject(projectId: number): Promise<ApiResponse<{ status: string; status_label: string }>> {
  return apiPost<{ status: string; status_label: string }>(`/api/v1/projects/${projectId}/disable`)
}

export function deleteProject(projectId: number): Promise<ApiResponse<{ deleted: boolean }>> {
  return apiPost<{ deleted: boolean }>(`/api/v1/projects/${projectId}/delete`)
}
