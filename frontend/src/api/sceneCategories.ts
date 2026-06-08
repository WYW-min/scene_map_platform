import { apiGet, apiPatch, apiPost } from './client'
import {
  downloadImportTemplate,
  runImportValidationJob,
  runImportJob,
} from './importJobs'
import {
  fetchProjectOptions as fetchSharedProjectOptions,
  type ProjectOption,
} from './projects'
import { sceneAreas, type SceneArea } from '../constants/enums'

export { sceneAreas }
export type { SceneArea }

export type { ProjectOption }

export type CategoryCandidate = {
  id: number
  name: string
  definition: string
}

export type SceneCategoryItem = {
  project_id: number
  project_code: string
  project_name: string
  project_owner_name: string
  level_1_id: number
  level_1_code: string
  level_1_name: string
  level_1_definition: string
  level_2_id: number
  level_2_code: string
  level_2_name: string
  level_2_definition: string
  level_3_id: number
  level_3_code: string
  level_3_name: string
  level_3_definition: string
  keywords: string[]
  area: SceneArea
  remark: string
  created_by_id: string
  created_by: string
  created_at: string
  updated_by_id: string
  updated_by: string
  updated_at: string
}

export type SceneCategoryList = {
  items: SceneCategoryItem[]
  total: number
}

export type SceneCategoryFilters = {
  projectId?: number
  level1Name?: string
  level2Name?: string
  level3Name?: string
  createdBy?: string
  area?: SceneArea
  page?: number
  pageSize?: number
}

export type ParentCategoryPayload =
  | { mode: 'existing'; id?: number }
  | { mode: 'new'; name: string; definition: string }

export type SceneCategoryCreatePayload = {
  project_id: number
  level_1: ParentCategoryPayload
  level_2: ParentCategoryPayload
  level_3_name: string
  level_3_definition: string
  keywords: string[]
  area: SceneArea
  remark: string
}

export type SceneCategoryUpdatePayload = {
  level_3_name: string
  level_3_definition: string
  keywords: string[]
  area: SceneArea
  remark: string
}

export type ImportRow = {
  level_1_name: string
  level_1_definition: string
  level_2_name: string
  level_2_definition: string
  level_3_name: string
  level_3_definition: string
  keywords: string
  area: SceneArea
  remark: string
}

export type ImportIssue = {
  row_number: number
  field: string
  message: string
}

export type ImportValidateResult = {
  valid: boolean
  import_batch_id?: string
  errors: ImportIssue[]
  warnings: ImportIssue[]
  summary: {
    total: number
    valid: number
  }
}

export type ImportCommitResult = {
  created: number
  import_batch_id: string
}

export async function fetchProjectOptions(): Promise<ProjectOption[]> {
  return fetchSharedProjectOptions()
}

export async function fetchSceneCategories(
  filters: SceneCategoryFilters,
): Promise<SceneCategoryList> {
  const params = new URLSearchParams()
  if (filters.projectId) params.set('project_id', String(filters.projectId))
  if (filters.level1Name) params.set('level_1_name', filters.level1Name)
  if (filters.level2Name) params.set('level_2_name', filters.level2Name)
  if (filters.level3Name) params.set('level_3_name', filters.level3Name)
  if (filters.createdBy) params.set('created_by', filters.createdBy)
  if (filters.area) params.set('area', filters.area)
  if (filters.page) params.set('page', String(filters.page))
  if (filters.pageSize) params.set('page_size', String(filters.pageSize))
  const query = params.toString()
  const resp = await apiGet<SceneCategoryList>(`/api/v1/scene-categories${query ? `?${query}` : ''}`)
  return resp.data
}

export async function fetchLevel1Candidates(projectId: number): Promise<CategoryCandidate[]> {
  const resp = await apiGet<CategoryCandidate[]>(
    `/api/v1/scene-categories/level-1?project_id=${projectId}`,
  )
  return resp.data
}

export async function fetchLevel2Candidates(level1Id: number): Promise<CategoryCandidate[]> {
  const resp = await apiGet<CategoryCandidate[]>(
    `/api/v1/scene-categories/level-1/${level1Id}/level-2`,
  )
  return resp.data
}

export async function createSceneCategory(payload: SceneCategoryCreatePayload) {
  return apiPost<SceneCategoryItem>('/api/v1/scene-categories', payload)
}

export async function updateSceneCategory(level3Id: number, payload: SceneCategoryUpdatePayload) {
  return apiPatch<SceneCategoryItem>(`/api/v1/scene-categories/level-3/${level3Id}`, payload)
}

export async function deleteSceneCategory(level3Id: number) {
  return apiPost<{ deleted: boolean }>(`/api/v1/scene-categories/level-3/${level3Id}/delete`)
}

export async function downloadSceneCategoryImportTemplate(): Promise<Blob> {
  return downloadImportTemplate('scene_category')
}

export async function validateSceneCategoryImport(projectId: number, rows: ImportRow[]) {
  return apiPost<ImportValidateResult>(`/api/v1/import-jobs/scene_category/validate?project_id=${projectId}`, { rows })
}

export async function validateSceneCategoryImportFile(
  projectId: number,
  file: File,
  onProgress?: Parameters<typeof runImportValidationJob>[3],
) {
  return runImportValidationJob('scene_category', projectId, file, onProgress)
}

export async function commitSceneCategoryImport(importBatchId: string) {
  const outcome = await runImportJob(importBatchId)
  return {
    code: outcome.ok ? 'OK' : 'IMPORT_JOB_FAILED',
    message: outcome.message || '',
    data: {
      created: Number(outcome.job?.result_summary.created || outcome.job?.succeeded_rows || 0),
      import_batch_id: importBatchId,
    },
    request_id: '',
  }
}
