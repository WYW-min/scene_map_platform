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

type RuleFieldCandidate = {
  source_field_name: string
  field_type: string
  default_label: string
  field_kind: 'text' | 'numeric' | 'datetime' | 'boolean' | string
  operators: string[]
}

type ProjectDetail = {
  id: number
  project_name: string
  project_code: string
}

type SceneCategory = {
  level_1_id: number
  level_1_name: string
  level_2_id: number
  level_2_name: string
  level_3_id: number
  level_3_name: string
}

type RuleDetail = {
  id: number
  rule_name: string
  status: 'unpublished' | 'active' | 'offline'
  current_version_label: string
  versions: unknown[]
}

type RolePage = {
  context: BrowserContext
  page: Page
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

async function waitImportJob(request: APIRequestContext, importBatchId: string) {
  await postJson(request, `/api/v1/import-jobs/${importBatchId}/start`)
  for (let index = 0; index < 60; index += 1) {
    const detail = await getJson<{
      status: string
      result_summary: Record<string, unknown>
    }>(request, `/api/v1/import-jobs/${importBatchId}`)
    if (!['running', 'cancelling'].includes(detail.status)) return detail
    await new Promise((resolve) => setTimeout(resolve, 100))
  }
  throw new Error('导入任务未在预期时间内完成')
}

async function patchJson<T>(request: APIRequestContext, path: string, data: unknown): Promise<T> {
  return unwrapOk<T>(await request.patch(path, { data }))
}

async function newRolePage(browser: Browser, roleCode: AuthRoleCode): Promise<RolePage> {
  const context = await browser.newContext()
  const page = await context.newPage()
  await loginByRealAuth(page, roleCode, '/standard-library')
  return { context, page }
}

async function buildProjectPayload(request: APIRequestContext, runId: number) {
  const owners = await getJson<OwnerOption[]>(request, '/api/v1/projects/owners')
  const owner = owners.find((item) => item.display_name.includes('运营')) ?? owners[0]
  expect(owner, '至少需要一个项目负责人候选').toBeTruthy()
  const { dataSource, fields } = await pickDataSourceWithFields(request)
  const displayFields = fields.slice(0, 2)
  const annotationField =
    fields.find((item) => item.source_field_name === 'pred_industry') ?? fields[2]
  return {
    project_name: `PW标准规则项目${runId}`,
    owner_id: owner.external_uid,
    owner_name: owner.display_name,
    start_date: '2026-05-01',
    end_date: '2026-12-31',
    description: `Playwright 标准规则项目 ${runId}`,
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

async function pickDataSourceWithFields(
  request: APIRequestContext,
): Promise<{ dataSource: DataSourceOption; fields: DataSourceField[] }> {
  const dataSources = await getJson<DataSourceOption[]>(request, '/api/v1/projects/data-sources')
  expect(dataSources.length, '至少需要一个 ClickHouse 数据源').toBeGreaterThan(0)
  const preferred = dataSources.find((item) => item.source_identifier === 'ODS_print_records')
  const candidates = preferred
    ? [preferred, ...dataSources.filter((item) => item !== preferred)]
    : dataSources
  const errors: string[] = []

  for (const dataSource of candidates) {
    const path = `/api/v1/projects/data-source-fields?source_identifier=${encodeURIComponent(
      dataSource.source_identifier,
    )}&connection_code=${encodeURIComponent(
      dataSource.connection_code,
    )}`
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

  throw new Error(`ClickHouse 数据源没有可用于标准规则 E2E 的字段元信息：${errors.join('；')}`)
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

function buildScenePayload(projectId: number, runId: number) {
  return {
    project_id: projectId,
    level_1: {
      mode: 'new',
      name: `PW规则一级${runId}`,
      definition: `Playwright 标准规则一级分类 ${runId}`,
    },
    level_2: {
      mode: 'new',
      name: `PW规则二级${runId}`,
      definition: `Playwright 标准规则二级分类 ${runId}`,
    },
    level_3_name: `PW规则三级${runId}`,
    level_3_definition: `Playwright 标准规则三级分类 ${runId}`,
    keywords: ['playwright', '规则'],
    area: '中国大陆',
    remark: 'Playwright 标准规则 E2E',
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

function buildRuleItem(field: RuleFieldCandidate, valueVariant: 'primary' | 'secondary') {
  if (field.field_kind === 'numeric') {
    return {
      operator: '大于',
      compare_value: valueVariant === 'primary' ? '0' : '1',
      compare_value_end: '',
    }
  }
  if (field.field_kind === 'datetime') {
    return {
      operator: '介于',
      compare_value: valueVariant === 'primary' ? '2026-01-01' : '2026-02-01',
      compare_value_end: valueVariant === 'primary' ? '2026-12-31' : '2026-11-30',
    }
  }
  if (field.field_kind === 'boolean') {
    return {
      operator: '等于',
      compare_value: valueVariant === 'primary' ? '是' : '否',
      compare_value_end: '',
    }
  }
  return {
    operator: '包含',
    compare_value: valueVariant === 'primary' ? '物流' : '售后',
    compare_value_end: '',
  }
}

function buildImportCompareValue(field: RuleFieldCandidate, valueVariant: 'primary' | 'secondary') {
  const item = buildRuleItem(field, valueVariant)
  return item.compare_value_end ? `${item.compare_value}~${item.compare_value_end}` : item.compare_value
}

function buildRulePayload(
  projectId: number,
  level3Id: number,
  ruleName: string,
  field: RuleFieldCandidate,
  publish = false,
  valueVariant: 'primary' | 'secondary' = 'primary',
) {
  const ruleItem = buildRuleItem(field, valueVariant)
  return {
    project_id: projectId,
    tertiary_category_id: level3Id,
    rule_name: ruleName,
    rule_type: 'deterministic',
    reference_text: 'Playwright 标准规则 E2E',
    publish,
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

test('标准规则库完整链路和角色权限', async ({ browser }) => {
  const runId = Date.now()
  const adminRole = await newRolePage(browser, 'admin')
  const operatorRole = await newRolePage(browser, 'operator')
  const generalRole = await newRolePage(browser, 'general')
  let project: ProjectDetail | undefined
  let scene: SceneCategory | undefined
  let rule: RuleDetail | undefined
  let importRule: RuleDetail | undefined

  try {
    project = await postJson<ProjectDetail>(
      adminRole.page.request,
      '/api/v1/projects',
      await buildProjectPayload(adminRole.page.request, runId),
    )
    scene = await postJson<SceneCategory>(
      adminRole.page.request,
      '/api/v1/scene-categories',
      buildScenePayload(project.id, runId),
    )
    scene = await postJson<SceneCategory>(
      adminRole.page.request,
      `/api/v1/scene-categories/level-3/${scene.level_3_id}/online`,
    )
    const ruleField = await pickRuleField(adminRole.page.request, project.id)

    await switchCurrentProject(adminRole.page, project.id, '/standard-library')
    await switchCurrentProject(operatorRole.page, project.id, '/standard-library')
    await switchCurrentProject(generalRole.page, project.id, '/standard-library')

    await expect(adminRole.page.getByText('规则列表')).toBeVisible()
    await expect(adminRole.page.getByRole('button', { name: /快速创建/ })).toBeVisible()
    await expect(generalRole.page.getByRole('button', { name: /快速创建/ })).toHaveCount(0)

    await expectForbidden(
      await generalRole.page.request.post('/api/v1/rules', {
        data: buildRulePayload(project.id, scene.level_3_id, `PW通用越权规则${runId}`, ruleField),
      }),
    )

    rule = await postJson<RuleDetail>(
      operatorRole.page.request,
      '/api/v1/rules',
      buildRulePayload(project.id, scene.level_3_id, `PW标准规则${runId}`, ruleField),
    )
    expect(rule.status).toBe('unpublished')
    expect(rule.current_version_label).toBe('V1.0')

    await expectForbidden(
      await operatorRole.page.request.post(`/api/v1/rules/${rule.id}/delete`),
    )

    const published = await postJson<{ status: string }>(
      adminRole.page.request,
      `/api/v1/rules/${rule.id}/publish`,
    )
    expect(published.status).toBe('active')

    const activeDelete = await adminRole.page.request.post(`/api/v1/rules/${rule.id}/delete`, {
      failOnStatusCode: false,
    })
    expect(activeDelete.status()).toBe(400)

    const offline = await postJson<{ status: string }>(
      adminRole.page.request,
      `/api/v1/rules/${rule.id}/offline`,
    )
    expect(offline.status).toBe('offline')

    const republished = await postJson<{ status: string }>(
      adminRole.page.request,
      `/api/v1/rules/${rule.id}/publish`,
    )
    expect(republished.status).toBe('active')

    const updatePayload = buildRulePayload(
      project.id,
      scene.level_3_id,
      rule.rule_name,
      ruleField,
      false,
      'secondary',
    )
    rule = await patchJson<RuleDetail>(adminRole.page.request, `/api/v1/rules/${rule.id}`, updatePayload)
    expect(rule.current_version_label).toBe('V1.1')
    expect(rule.versions.length).toBeGreaterThanOrEqual(2)

    const validateImport = await postJson<{
      import_batch_id: string
      summary: { total: number; valid: number }
    }>(
      operatorRole.page.request,
      `/api/v1/import-jobs/standard_rule/validate?project_id=${project.id}`,
      {
        rows: [
          {
            project_id: project.id,
            level_1_name: scene.level_1_name,
            level_2_name: scene.level_2_name,
            level_3_name: scene.level_3_name,
            rule_name: `PW导入标准规则${runId}`,
            rule_type: '确定性',
            item_order: 1,
            source_field_name: ruleField.source_field_name,
            operator: buildRuleItem(ruleField, 'primary').operator,
            compare_value: buildImportCompareValue(ruleField, 'primary'),
            weight: 100,
            logic_relation: '',
            reference_text: '',
          },
        ],
      },
    )
    expect(validateImport.summary.valid).toBe(1)
    const importJob = await waitImportJob(operatorRole.page.request, validateImport.import_batch_id)
    expect(importJob.status).toBe('succeeded')
    expect(importJob.result_summary.created_rules).toBe(1)
    const importedList = await getJson<{ items: RuleDetail[]; total: number }>(
      adminRole.page.request,
      `/api/v1/rules?project_id=${project.id}&keyword=${encodeURIComponent(
        `PW导入标准规则${runId}`,
      )}`,
    )
    expect(importedList.total).toBe(1)
    importRule = importedList.items[0]

    await switchCurrentProject(adminRole.page, project.id, '/standard-library')
    await expect(adminRole.page.getByText('规则列表')).toBeVisible()
  } finally {
    await cleanupRule(adminRole.page.request, importRule?.id)
    await cleanupRule(adminRole.page.request, rule?.id)
    await cleanupScene(adminRole.page.request, scene?.level_3_id)
    await cleanupProject(adminRole.page.request, project?.id)
    await Promise.allSettled([
      adminRole.context.close(),
      operatorRole.context.close(),
      generalRole.context.close(),
    ])
  }
})
