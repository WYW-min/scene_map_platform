import {
  expect,
  test,
  type APIRequestContext,
  type APIResponse,
  type Page,
} from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'
import { switchCurrentProject } from '../support/projectContext'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type AuthSession = {
  user?: Record<string, unknown>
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
}

type SceneCategory = {
  level_1_id: number
  level_1_name: string
  level_2_id: number
  level_2_name: string
  level_3_id: number
  level_3_name: string
}

type RuleFieldCandidate = {
  source_field_name: string
  field_type: string
  default_label: string
  field_kind: 'text' | 'numeric' | 'datetime' | 'boolean' | string
  operators: string[]
}

type RuleDetail = {
  id: number
  rule_name: string
  status: string
}

type AnnotationBatch = {
  id: number
  batch_code: string
  batch_name: string
  status: string
  task_total: number
}

type AnnotationTask = {
  id: number
  task_version: number
  current_handler_id: string
  status: string
}

type AnnotationTaskDetail = AnnotationTask & {
  annotation_items: Array<{ id: number }>
  result_options: Array<{ id: number; result_name: string; result_code: string }>
  current_results: Array<{ annotation_item_id: number; result_option_id: number }>
}

const DATA_SOURCE_FIELDS_TIMEOUT_MS = 15_000
const CLEANUP_REQUEST_TIMEOUT_MS = 10_000

test.setTimeout(120_000)

async function unwrapOk<T>(response: APIResponse): Promise<T> {
  const body = (await response.json()) as ApiEnvelope<T>
  expect(
    response.ok(),
    `${response.url()} -> ${response.status()} ${body.code}: ${body.message}`,
  ).toBe(true)
  expect(body.code).toBe('OK')
  return body.data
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

function textField(source: Record<string, unknown>, keys: string[]) {
  for (const key of keys) {
    const value = source[key]
    if (value !== undefined && value !== null && String(value).trim()) return String(value).trim()
  }
  return ''
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

async function bestEffort(action: () => Promise<unknown>) {
  try {
    await action()
  } catch {
    // Smoke cleanup should not mask the original assertion failure.
  }
}

async function pickDataSourceWithFields(
  request: APIRequestContext,
): Promise<{ dataSource: DataSourceOption; fields: DataSourceField[] }> {
  const dataSources = await getJson<DataSourceOption[]>(request, '/api/v1/projects/data-sources')
  expect(dataSources.length, '至少需要一个数据源').toBeGreaterThan(0)
  const preferred = dataSources.find((item) => item.source_identifier === 'ODS_print_records')
  const candidates = preferred
    ? [preferred, ...dataSources.filter((item) => item !== preferred)]
    : dataSources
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

  throw new Error(`没有找到可用于闭环 smoke 的数据源字段元信息：${errors.join('；')}`)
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
    project_name: `PW闭环项目${runId}`,
    owner_id: owner.external_uid,
    owner_name: owner.display_name,
    start_date: '2026-05-01',
    end_date: '2026-12-31',
    description: `Playwright 闭环 smoke 项目 ${runId}`,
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
      { result_name: '通过', result_code: 'pass', sort_order: 1 },
      { result_name: '待定', result_code: 'pending', sort_order: 2 },
      { result_name: '不通过', result_code: 'reject', sort_order: 3 },
    ],
    data_display_config: {
      display_modules: [
        'overview_pie',
        'batch_completion',
        'batch_recognition_accuracy',
        'batch_annotation_item_accuracy',
      ],
      positive_result_codes: ['pass'],
      coverage_conditions: [],
    },
  }
}

function buildScenePayload(projectId: number, runId: number) {
  return {
    project_id: projectId,
    level_1: {
      mode: 'new',
      name: `PW闭环一级${runId}`,
      definition: `Playwright 闭环一级分类 ${runId}`,
    },
    level_2: {
      mode: 'new',
      name: `PW闭环二级${runId}`,
      definition: `Playwright 闭环二级分类 ${runId}`,
    },
    level_3_name: `PW闭环三级${runId}`,
    level_3_definition: `Playwright 闭环三级分类 ${runId}`,
    keywords: ['playwright', '闭环'],
    area: '中国大陆',
    remark: 'Playwright 闭环 smoke',
  }
}

async function pickRuleField(request: APIRequestContext, projectId: number): Promise<RuleFieldCandidate> {
  const fields = await getJson<RuleFieldCandidate[]>(
    request,
    `/api/v1/rules/field-candidates?project_id=${projectId}`,
  )
  const field =
    fields.find((item) => item.field_kind === 'text' && item.operators.includes('包含')) ??
    fields.find((item) => item.operators.length > 0)
  expect(field, '当前项目至少需要一个可用于标准规则的字段').toBeTruthy()
  return field!
}

function buildRuleItem(field: RuleFieldCandidate) {
  if (field.field_kind === 'numeric') {
    return { operator: '大于', compare_value: '0', compare_value_end: '' }
  }
  if (field.field_kind === 'datetime') {
    return {
      operator: '介于',
      compare_value: '2026-01-01',
      compare_value_end: '2026-12-31',
    }
  }
  if (field.field_kind === 'boolean') {
    return { operator: '等于', compare_value: '是', compare_value_end: '' }
  }
  return { operator: '包含', compare_value: '物流', compare_value_end: '' }
}

function buildRulePayload(
  projectId: number,
  level3Id: number,
  ruleName: string,
  field: RuleFieldCandidate,
) {
  const ruleItem = buildRuleItem(field)
  return {
    project_id: projectId,
    tertiary_category_id: level3Id,
    rule_name: ruleName,
    rule_type: 'deterministic',
    reference_text: 'Playwright 闭环 smoke',
    publish: true,
    items: [
      {
        source_field_name: field.source_field_name,
        field_type: field.field_type,
        field_label: field.default_label || field.source_field_name,
        operator: ruleItem.operator,
        compare_value: ruleItem.compare_value,
        compare_value_end: ruleItem.compare_value_end,
        weight: 100,
        logic_relation: '',
        remark: '',
        sort_order: 1,
      },
    ],
  }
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

async function cleanupRule(request: APIRequestContext, ruleId: number | undefined) {
  if (!ruleId) return
  await bestEffort(() =>
    request.post(`/api/v1/rules/${ruleId}/offline`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
  await bestEffort(() =>
    request.post(`/api/v1/rules/${ruleId}/delete`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
}

async function cleanupScene(request: APIRequestContext, level3Id: number | undefined) {
  if (!level3Id) return
  await bestEffort(() =>
    request.post(`/api/v1/scene-categories/level-3/${level3Id}/offline`, {
      failOnStatusCode: false,
      timeout: CLEANUP_REQUEST_TIMEOUT_MS,
    }),
  )
  await bestEffort(() =>
    request.post(`/api/v1/scene-categories/level-3/${level3Id}/delete`, {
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

async function listMineTasks(request: APIRequestContext, batchId: number) {
  const data = await getJson<{ items: AnnotationTask[]; total: number }>(
    request,
    `/api/v1/annotation/batches/${batchId}/tasks?page_size=50&scope=mine`,
  )
  return data.items
}

async function completeOneTask(request: APIRequestContext, taskId: number) {
  const detail = await getJson<AnnotationTaskDetail>(request, `/api/v1/annotation/tasks/${taskId}`)
  const passOption =
    detail.result_options.find((item) => item.result_code === 'pass') ??
    detail.result_options.find((item) => item.result_name.includes('通过')) ??
    detail.result_options[0]
  expect(passOption, '标注任务至少需要一个结果选项').toBeTruthy()
  expect(detail.annotation_items.length, '标注任务至少需要一个标注项').toBeGreaterThan(0)

  const saved = await postJson<AnnotationTaskDetail>(
    request,
    `/api/v1/annotation/tasks/${taskId}/save-annotation`,
    {
      task_version: detail.task_version,
      results: detail.annotation_items.map((item) => ({
        annotation_item_id: item.id,
        result_option_id: passOption.id,
        remark: 'Playwright 闭环 smoke',
      })),
    },
  )
  expect(saved.status).toBe('annotated')
  expect(saved.current_results.length).toBe(detail.annotation_items.length)
  return saved
}

async function assertOverviewVisible(page: Page, projectId: number) {
  await switchCurrentProject(page, projectId, '/annotation/overview')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('大盘数据', { exact: true })).toBeVisible()
  await expect(page.getByText('我的标注', { exact: true })).toBeVisible()
}

test('项目配置到标注完成业务闭环冒烟', async ({ page }) => {
  const runId = Date.now()
  const session = (await loginByRealAuth(page, 'admin', '/information/projects')) as AuthSession
  const user = session.user ?? {}
  const adminUserId = textField(user, ['user_id', 'uid', 'id', 'name'])
  const adminUserName =
    textField(user, ['display_name', 'real_name', 'nick_name', 'username', 'name']) || adminUserId
  expect(adminUserId, 'admin 登录 session 缺少用户 ID').toBeTruthy()

  let project: ProjectDetail | undefined
  let scene: SceneCategory | undefined
  let rule: RuleDetail | undefined
  let batch: AnnotationBatch | undefined

  try {
    project = await postJson<ProjectDetail>(
      page.request,
      '/api/v1/projects',
      await buildProjectPayload(page.request, runId),
    )
    scene = await postJson<SceneCategory>(
      page.request,
      '/api/v1/scene-categories',
      buildScenePayload(project.id, runId),
    )
    scene = await postJson<SceneCategory>(
      page.request,
      `/api/v1/scene-categories/level-3/${scene.level_3_id}/online`,
    )

    const ruleField = await pickRuleField(page.request, project.id)
    rule = await postJson<RuleDetail>(
      page.request,
      '/api/v1/rules',
      buildRulePayload(project.id, scene.level_3_id, `PW闭环规则${runId}`, ruleField),
    )
    expect(rule.status).toBe('active')

    batch = await postJson<AnnotationBatch>(page.request, '/api/v1/annotation/batches', {
      project_id: project.id,
      batch_name: `PW闭环批次${runId}`,
      description: `Playwright 闭环 smoke 批次 ${runId}`,
      limit_count: 1,
      conditions: [],
    })
    expect(batch.task_total).toBeGreaterThan(0)

    const published = await postJson<{ status: string; assigned_count: number }>(
      page.request,
      `/api/v1/annotation/batches/${batch.id}/publish`,
      {
        assignments: [
          {
            target_user_id: adminUserId,
            target_user_name: adminUserName,
            assign_count: batch.task_total,
            conditions: [],
          },
        ],
      },
    )
    expect(published.status).toBe('in_progress')
    expect(published.assigned_count).toBe(batch.task_total)

    const tasks = await listMineTasks(page.request, batch.id)
    expect(tasks.length).toBe(batch.task_total)
    expect(new Set(tasks.map((task) => task.current_handler_id))).toEqual(new Set([adminUserId]))

    await completeOneTask(page.request, tasks[0].id)

    const personalCompleted = await postJson<{ batch_completed: boolean; status: string }>(
      page.request,
      `/api/v1/annotation/batches/${batch.id}/complete-assignment`,
    )
    expect(personalCompleted.batch_completed).toBe(false)
    expect(personalCompleted.status).toBe('in_progress')

    const batchCompleted = await postJson<{ batch_completed: boolean; status: string }>(
      page.request,
      `/api/v1/annotation/batches/${batch.id}/complete-annotation`,
    )
    expect(batchCompleted.batch_completed).toBe(true)
    expect(batchCompleted.status).toBe('annotation_completed')

    await assertOverviewVisible(page, project.id)
    await switchCurrentProject(page, project.id, `/annotation/batches/${batch.id}?task_scope=mine`)
    await page.waitForLoadState('networkidle')
    await expect(page.getByText('标注工作台')).toBeVisible()
    await expect(page.getByText('已标注').first()).toBeVisible()
  } finally {
    await cleanupBatch(page.request, batch?.id)
    await cleanupRule(page.request, rule?.id)
    await cleanupScene(page.request, scene?.level_3_id)
    await cleanupProject(page.request, project?.id)
  }
})
