import {
  expect,
  test,
  type APIRequestContext,
  type APIResponse,
  type Browser,
  type BrowserContext,
  type Page,
} from '../playwright'
import { loginByRealAuth, type AuthRoleCode } from '../support/iamAuth'
import { switchCurrentProject } from '../support/projectContext'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type OwnerOption = {
  external_uid: string
  display_name: string
}

type DataSourceOption = {
  connection_code: string
  source_name: string
  source_identifier: string
  description: string
}

type DataSourceField = {
  source_field_name: string
  field_type: string
  default_label: string
}

type ProjectDetail = {
  id: number
  project_code: string
  project_name: string
  result_options: Array<{ id: number; result_name: string }>
  annotation_items: Array<{ id: number; item_alias: string }>
}

type AnnotationBatch = {
  id: number
  batch_code: string
  batch_name: string
  status: string
  status_label: string
  task_total: number
}

type AnnotationTask = {
  id: number
  task_version: number
  current_handler_id: string
  status: string
}

type RolePage = {
  context: BrowserContext
  page: Page
  userId: string
  userName: string
}

type AuthSession = {
  user?: Record<string, unknown>
}

const DATA_SOURCE_FIELDS_TIMEOUT_MS = 15_000
const CLEANUP_REQUEST_TIMEOUT_MS = 10_000

async function unwrapOk<T>(response: APIResponse): Promise<T> {
  const body = (await response.json()) as ApiEnvelope<T>
  expect(
    response.ok(),
    `${response.url()} -> ${response.status()} ${body.code}: ${body.message}`,
  ).toBe(true)
  expect(body.code).toBe('OK')
  return body.data
}

async function unwrapBusinessError(response: APIResponse): Promise<ApiEnvelope<unknown>> {
  expect(response.ok()).toBe(false)
  return (await response.json()) as ApiEnvelope<unknown>
}

async function expectForbidden(response: APIResponse) {
  const body = await unwrapBusinessError(response)
  expect(response.status()).toBe(403)
  expect(body.code).toBe('FORBIDDEN')
}

async function getJson<T>(request: APIRequestContext, path: string): Promise<T> {
  return unwrapOk<T>(await request.get(path))
}

async function getJsonWithTimeout<T>(
  request: APIRequestContext,
  path: string,
  timeoutMs: number,
): Promise<T> {
  return unwrapOk<T>(await request.get(path, { timeout: timeoutMs }))
}

async function postJson<T>(request: APIRequestContext, path: string, data?: unknown): Promise<T> {
  return unwrapOk<T>(await request.post(path, { data }))
}

async function newRolePage(browser: Browser, roleCode: AuthRoleCode): Promise<RolePage> {
  const context = await browser.newContext()
  const page = await context.newPage()
  const session = await loginByRealAuth(page, roleCode, '/annotation/batches') as AuthSession
  const user = session.user ?? {}
  const userId = textField(user, ['user_id', 'uid', 'id', 'name'])
  const userName = textField(user, ['display_name', 'real_name', 'nick_name', 'username', 'name']) || userId
  expect(userId, `${roleCode} 登录 session 缺少用户 ID`).toBeTruthy()
  return { context, page, userId, userName }
}

function textField(source: Record<string, unknown>, keys: string[]) {
  for (const key of keys) {
    const value = source[key]
    if (value !== undefined && value !== null && String(value).trim()) return String(value).trim()
  }
  return ''
}

async function pickDataSourceWithFields(
  request: APIRequestContext,
): Promise<{ dataSource: DataSourceOption; fields: DataSourceField[] }> {
  const dataSources = await getJson<DataSourceOption[]>(request, '/api/v1/projects/data-sources')
  const preferred = dataSources.find((item) => item.source_identifier === 'ODS_print_records')
  const candidates = preferred ? [preferred, ...dataSources.filter((item) => item !== preferred)] : dataSources
  const errors: string[] = []
  for (const dataSource of candidates) {
    const path = `/api/v1/projects/data-source-fields?source_identifier=${encodeURIComponent(
      dataSource.source_identifier,
    )}&connection_code=${encodeURIComponent(dataSource.connection_code)}`
    try {
      const fields = await getJsonWithTimeout<DataSourceField[]>(
        request,
        path,
        DATA_SOURCE_FIELDS_TIMEOUT_MS,
      )
      if (fields.length >= 3) return { dataSource, fields }
      errors.push(`${dataSource.source_identifier}: 字段数量不足 ${fields.length}`)
    } catch (error) {
      errors.push(`${dataSource.source_identifier}: ${errorMessage(error)}`)
    }
  }
  throw new Error(`ClickHouse 数据源没有可用于标注管理 E2E 的字段元信息：${errors.join('；')}`)
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

async function bestEffort(action: () => Promise<unknown>) {
  try {
    await action()
  } catch {
    // Cleanup is best-effort so teardown noise does not hide the real assertion result.
  }
}

async function buildProjectPayload(request: APIRequestContext, runId: number) {
  const owners = await getJson<OwnerOption[]>(request, '/api/v1/projects/owners')
  const owner = owners.find((item) => item.display_name.includes('运营')) ?? owners[0]
  expect(owner, '至少需要一个项目负责人候选').toBeTruthy()
  const { dataSource, fields } = await pickDataSourceWithFields(request)
  const displayFields = fields.slice(0, 3)
  const annotationField =
    fields.find((item) => item.source_field_name === 'pred_usage') ??
    fields.find((item) => item.source_field_name === 'pred_industry') ??
    fields[2]
  return {
    project_name: `PW标注管理项目${runId}`,
    owner_id: owner.external_uid,
    owner_name: owner.display_name,
    start_date: '2026-05-01',
    end_date: '2026-12-31',
    description: `Playwright 标注管理项目 ${runId}`,
    data_source: {
      connection_code: dataSource.connection_code,
      source_name: dataSource.source_name,
      source_identifier: dataSource.source_identifier,
      description: dataSource.description,
    },
    display_fields: displayFields.map((field, index) => ({
      source_field_name: field.source_field_name,
      field_type: field.field_type,
      display_alias: field.default_label,
      sort_order: index + 1,
    })),
    annotation_items: [
      {
        source_field_name: annotationField.source_field_name,
        field_type: annotationField.field_type,
        item_alias: annotationField.default_label,
        sort_order: 1,
      },
    ],
    result_options: [
      { result_name: '通过', sort_order: 1 },
      { result_name: '待定', sort_order: 2 },
      { result_name: '不通过', sort_order: 3 },
    ],
  }
}

async function createBatch(request: APIRequestContext, projectId: number, runId: number) {
  return postJson<AnnotationBatch>(request, '/api/v1/annotation/batches', {
    project_id: projectId,
    batch_name: `PW标注批次${runId}`,
    description: `Playwright 标注批次 ${runId}`,
    limit_count: 3,
    conditions: [],
  })
}

async function listTasks(request: APIRequestContext, batchId: number) {
  const data = await getJson<{ items: AnnotationTask[]; total: number }>(
    request,
    `/api/v1/annotation/batches/${batchId}/tasks?page_size=50`,
  )
  return data.items
}

async function cleanupBatch(request: APIRequestContext, batchId: number | undefined) {
  if (!batchId) return
  await bestEffort(() =>
    request.post(`/api/v1/annotation/batches/${batchId}/close`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
  await bestEffort(() =>
    request.post(`/api/v1/annotation/batches/${batchId}/delete`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
}

async function cleanupProject(request: APIRequestContext, projectId: number | undefined) {
  if (!projectId) return
  await bestEffort(() =>
    request.post(`/api/v1/projects/${projectId}/disable`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
  await bestEffort(() =>
    request.post(`/api/v1/projects/${projectId}/delete`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
}

async function expectBatchVisible(page: Page, batchName: string) {
  await expect(page.locator('.scene-list-title strong').getByText('标注批次', { exact: true })).toBeVisible()
  await expect(batchCard(page, batchName)).toBeVisible()
}

function batchCard(page: Page, batchName: string) {
  return page.locator('.annotation-batch-card-row').filter({ hasText: batchName })
}

test('标注管理完整链路和角色权限', async ({ browser }) => {
  const runId = Date.now()
  const adminRole = await newRolePage(browser, 'admin')
  const operatorRole = await newRolePage(browser, 'operator')
  const generalRole = await newRolePage(browser, 'general')
  let project: ProjectDetail | undefined
  let batch: AnnotationBatch | undefined

  try {
    project = await postJson<ProjectDetail>(
      adminRole.page.request,
      '/api/v1/projects',
      await buildProjectPayload(adminRole.page.request, runId),
    )
    batch = await createBatch(adminRole.page.request, project.id, runId)

    await switchCurrentProject(adminRole.page, project.id, '/annotation/batches')
    await expectBatchVisible(adminRole.page, batch.batch_name)
    await expect(adminRole.page.getByRole('button', { name: /新建批次/ })).toBeVisible()
    await expect(batchCard(adminRole.page, batch.batch_name).getByRole('button', { name: /发布/ })).toBeVisible()

    await switchCurrentProject(operatorRole.page, project.id, '/annotation/batches')
    await expectBatchVisible(operatorRole.page, batch.batch_name)
    await expect(batchCard(operatorRole.page, batch.batch_name).getByRole('button', { name: /删除/ })).toHaveCount(0)

    await expectForbidden(
      await generalRole.page.request.post('/api/v1/annotation/batches', {
        data: {
          project_id: project.id,
          batch_name: `PW通用越权批次${runId}`,
          description: '',
          limit_count: 1,
          conditions: [],
        },
      }),
    )

    const published = await postJson<{ status: string; assigned_count: number }>(
      adminRole.page.request,
      `/api/v1/annotation/batches/${batch.id}/publish`,
      {
        assignments: [
          {
            target_user_id: generalRole.userId,
            target_user_name: generalRole.userName,
            assign_count: 2,
            conditions: [],
          },
        ],
      },
    )
    expect(published.status).toBe('in_progress')
    expect(published.assigned_count).toBe(batch.task_total)

    await switchCurrentProject(generalRole.page, project.id, '/annotation/batches')
    await expectBatchVisible(generalRole.page, batch.batch_name)
    await batchCard(generalRole.page, batch.batch_name).click()
    await expect(generalRole.page).toHaveURL(new RegExp(`/annotation/batches/${batch.id}`))
    await expect(generalRole.page.getByText('标注工作台')).toBeVisible()
    await expect(generalRole.page.getByText('当前：我的任务')).toBeVisible()
    await expect(generalRole.page.getByRole('button', { name: /标注完成/ })).toBeVisible()

    const generalTasks = await listTasks(generalRole.page.request, batch.id)
    expect(generalTasks.length).toBeGreaterThan(0)
    expect(new Set(generalTasks.map((task) => task.current_handler_id))).toEqual(new Set([generalRole.userId]))

    await switchCurrentProject(adminRole.page, project.id, `/annotation/batches/${batch.id}`)
    await expect(adminRole.page.getByText('标注工作台')).toBeVisible()
    await expect(adminRole.page.getByRole('button', { name: /查看我的/ })).toBeVisible()
    await adminRole.page.getByRole('button', { name: /查看我的/ }).click()
    await expect(adminRole.page.getByText('当前：我的任务')).toBeVisible()
  } finally {
    await cleanupBatch(adminRole.page.request, batch?.id)
    await cleanupProject(adminRole.page.request, project?.id)
    await Promise.allSettled([
      adminRole.context.close(),
      operatorRole.context.close(),
      generalRole.context.close(),
    ])
  }
})
