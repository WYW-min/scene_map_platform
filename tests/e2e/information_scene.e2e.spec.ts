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
  project_name: string
  status: string
  data_source: {
    connection_code: string
    source_name: string
    source_identifier: string
    description: string
  }
}

type ProjectPayload = {
  project_name: string
  owner_id: string
  owner_name: string
  start_date: string
  end_date: string
  description: string
  data_source: {
    connection_code: string
    source_name: string
    source_identifier: string
    description: string
  }
  display_fields: Array<{
    source_field_name: string
    field_type: string
    display_alias: string
    sort_order: number
  }>
  annotation_items: Array<{
    source_field_name: string
    field_type: string
    item_alias: string
    sort_order: number
  }>
  result_options: Array<{
    result_name: string
    result_code: string
    sort_order: number
  }>
  data_display_config: {
    display_modules: string[]
    positive_result_codes: string[]
    coverage_conditions: unknown[]
  }
}

type SceneCategory = {
  project_id: number
  project_name: string
  level_1_id: number
  level_1_name: string
  level_2_id: number
  level_2_name: string
  level_3_id: number
  level_3_name: string
  level_3_definition: string
  keywords: string[]
  area: string
  remark: string
}

type SceneCategoryList = {
  items: SceneCategory[]
  total: number
}

type SceneActionVisibility = {
  create: boolean
  import: boolean
  edit: boolean
  status: boolean
  delete: boolean
}

type RolePage = {
  context: BrowserContext
  page: Page
}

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
  await loginByRealAuth(page, roleCode, '/information/scenes')
  return { context, page }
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

  for (const dataSource of candidates) {
    const fields = await getJson<DataSourceField[]>(
      request,
      `/api/v1/projects/data-source-fields?source_identifier=${encodeURIComponent(
        dataSource.source_identifier,
      )}&connection_code=${encodeURIComponent(dataSource.connection_code)}`,
    )
    if (fields.length >= 3) {
      return { dataSource, fields }
    }
  }
  throw new Error('ClickHouse 数据源没有可用于场景信息 E2E 的字段元信息')
}

async function buildProjectPayload(
  request: APIRequestContext,
  projectName: string,
  description: string,
): Promise<ProjectPayload> {
  const owners = await getJson<OwnerOption[]>(request, '/api/v1/projects/owners')
  const owner = owners.find((item) => item.display_name.includes('运营')) ?? owners[0]
  expect(owner, '至少需要一个项目负责人候选').toBeTruthy()

  const { dataSource, fields } = await pickDataSourceWithFields(request)
  const displayFields = fields.slice(0, 2)
  const annotationField =
    fields.find((item) => item.source_field_name === 'pred_industry') ?? fields[2]

  return {
    project_name: projectName,
    owner_id: owner.external_uid,
    owner_name: owner.display_name,
    start_date: '2026-05-01',
    end_date: '2026-12-31',
    description,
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

function buildScenePayload(projectId: number, runId: number, level3Name: string) {
  return {
    project_id: projectId,
    level_1: {
      mode: 'new',
      name: `PW场景一级${runId}`,
      definition: `Playwright 场景信息一级分类 ${runId}`,
    },
    level_2: {
      mode: 'new',
      name: `PW场景二级${runId}`,
      definition: `Playwright 场景信息二级分类 ${runId}`,
    },
    level_3_name: level3Name,
    level_3_definition: `Playwright 场景信息三级分类 ${runId}`,
    keywords: ['playwright', '场景'],
    area: '中国大陆',
    remark: 'Playwright 场景信息 E2E',
  }
}

async function cleanupScenes(request: APIRequestContext, level3Ids: number[]) {
  for (const level3Id of [...new Set(level3Ids)].reverse()) {
    await request.post(`/api/v1/scene-categories/level-3/${level3Id}/delete`, {
      failOnStatusCode: false,
    })
  }
}

async function cleanupProjects(request: APIRequestContext, projectIds: number[]) {
  for (const projectId of [...new Set(projectIds)].reverse()) {
    await request.post(`/api/v1/projects/${projectId}/disable`, { failOnStatusCode: false })
    await request.post(`/api/v1/projects/${projectId}/delete`, { failOnStatusCode: false })
  }
}

async function expectSceneActions(
  page: Page,
  projectId: number,
  level3Name: string,
  visibility: SceneActionVisibility,
) {
  await switchCurrentProject(page, projectId, '/information/scenes')
  const row = page.locator('tr', { hasText: level3Name }).first()
  await expect(row).toBeVisible()

  const createButton = page.getByRole('button', { name: /快速创建/ })
  if (visibility.create) {
    await expect(createButton).toBeVisible()
  } else {
    await expect(createButton).toHaveCount(0)
  }

  const importButton = page.getByRole('button', { name: /批量导入/ })
  if (visibility.import) {
    await expect(importButton).toBeVisible()
  } else {
    await expect(importButton).toHaveCount(0)
  }

  const editButton = row.getByRole('button', { name: '编辑' })
  if (visibility.edit) {
    await expect(editButton).toBeVisible()
  } else {
    await expect(editButton).toHaveCount(0)
  }

  const statusButton = row.getByRole('button', { name: /上线|下线/ })
  if (visibility.status) {
    await expect(statusButton).toBeVisible()
  } else {
    await expect(statusButton).toHaveCount(0)
  }

  const deleteButton = row.getByRole('button', { name: '删除' })
  if (visibility.delete) {
    await expect(deleteButton).toBeVisible()
  } else {
    await expect(deleteButton).toHaveCount(0)
  }
}

test('信息配置-场景信息真实链路覆盖通用角色、运营人员和管理员', async ({ browser }) => {
  const runId = Date.now()
  const projectName = `PW场景信息项目${runId}`
  const adminLevel3Name = `PW场景三级${runId}`
  const operatorLevel3Name = `PW运营场景三级${runId}`
  const importLevel3Name = `PW导入场景三级${runId}`
  const cleanupProjectIds: number[] = []
  const cleanupLevel3Ids: number[] = []
  let adminRole: RolePage | undefined

  try {
    adminRole = await newRolePage(browser, 'admin')
    const projectPayload = await buildProjectPayload(
      adminRole.page.request,
      projectName,
      `Playwright 场景信息提测自测 ${runId}`,
    )
    const project = await postJson<ProjectDetail>(
      adminRole.page.request,
      '/api/v1/projects',
      projectPayload,
    )
    cleanupProjectIds.push(project.id)

    const scenePayload = buildScenePayload(project.id, runId, adminLevel3Name)
    const adminScene = await postJson<SceneCategory>(
      adminRole.page.request,
      '/api/v1/scene-categories',
      scenePayload,
    )
    cleanupLevel3Ids.push(adminScene.level_3_id)

    const duplicate = await unwrapBusinessError(
      await adminRole.page.request.post('/api/v1/scene-categories', { data: scenePayload }),
    )
    expect(duplicate.code).toBe('DUPLICATE')

    const list = await getJson<SceneCategoryList>(
      adminRole.page.request,
      `/api/v1/scene-categories?project_id=${project.id}&level_3_name=${encodeURIComponent(
        adminLevel3Name,
      )}`,
    )
    expect(list.total).toBe(1)
    expect(list.items[0].level_1_name).toBe(adminScene.level_1_name)

    await expectSceneActions(adminRole.page, project.id, adminLevel3Name, {
      create: true,
      import: true,
      edit: true,
      status: true,
      delete: true,
    })

    const generalRole = await newRolePage(browser, 'general')
    try {
      await expectSceneActions(generalRole.page, project.id, adminLevel3Name, {
        create: false,
        import: false,
        edit: false,
        status: false,
        delete: false,
      })
      await expectForbidden(
        await generalRole.page.request.post('/api/v1/scene-categories', {
          data: {
            ...scenePayload,
            level_3_name: `PW通用越权场景${runId}`,
          },
        }),
      )
      await expectForbidden(
        await generalRole.page.request.post(
          `/api/v1/scene-categories/level-3/${adminScene.level_3_id}/delete`,
        ),
      )
    } finally {
      await generalRole.context.close()
    }

    const operatorRole = await newRolePage(browser, 'operator')
    try {
      await expectSceneActions(operatorRole.page, project.id, adminLevel3Name, {
        create: true,
        import: true,
        edit: true,
        status: true,
        delete: false,
      })
      const operatorScene = await postJson<SceneCategory>(
        operatorRole.page.request,
        '/api/v1/scene-categories',
        {
          project_id: project.id,
          level_1: { mode: 'existing', id: adminScene.level_1_id },
          level_2: { mode: 'existing', id: adminScene.level_2_id },
          level_3_name: operatorLevel3Name,
          level_3_definition: `运营人员新增场景 ${runId}`,
          keywords: ['运营', '新增'],
          area: '中国大陆',
          remark: '运营人员新增',
        },
      )
      cleanupLevel3Ids.push(operatorScene.level_3_id)

      const updated = await patchJson<SceneCategory>(
        operatorRole.page.request,
        `/api/v1/scene-categories/level-3/${operatorScene.level_3_id}`,
        {
          level_3_name: `${operatorLevel3Name}编辑`,
          level_3_definition: '运营人员编辑三级分类',
          keywords: ['运营', '编辑'],
          area: '海外',
          remark: '运营人员编辑',
        },
      )
      expect(updated.area).toBe('海外')
      expect(updated.keywords).toEqual(['运营', '编辑'])

      const validate = await postJson<{
        valid: boolean
        import_batch_id: string
        summary: { total: number; valid: number }
      }>(
        operatorRole.page.request,
        `/api/v1/import-jobs/scene_category/validate?project_id=${project.id}`,
        {
          rows: [
            {
              project_id: project.id,
              level_1_name: adminScene.level_1_name,
              level_1_definition: '已有定义不会覆盖',
              level_2_name: adminScene.level_2_name,
              level_2_definition: '已有定义不会覆盖',
              level_3_name: importLevel3Name,
              level_3_definition: '运营人员导入三级分类',
              keywords: '导入;场景',
              area: '中国大陆',
              remark: '运营人员导入',
            },
          ],
        },
      )
      expect(validate.valid).toBe(true)
      expect(validate.summary.valid).toBe(1)

      const committed = await waitImportJob(operatorRole.page.request, validate.import_batch_id)
      expect(committed.status).toBe('succeeded')
      expect(committed.result_summary.created).toBe(1)

      const imported = await getJson<SceneCategoryList>(
        operatorRole.page.request,
        `/api/v1/scene-categories?project_id=${project.id}&level_3_name=${encodeURIComponent(
          importLevel3Name,
        )}`,
      )
      expect(imported.total).toBe(1)
      cleanupLevel3Ids.push(imported.items[0].level_3_id)

      await expectForbidden(
        await operatorRole.page.request.post(
          `/api/v1/scene-categories/level-3/${adminScene.level_3_id}/delete`,
        ),
      )
    } finally {
      await operatorRole.context.close()
    }

    await cleanupScenes(adminRole.page.request, cleanupLevel3Ids)
    cleanupLevel3Ids.length = 0

    await postJson<{ status: string }>(adminRole.page.request, `/api/v1/projects/${project.id}/disable`)
    const deleted = await postJson<{ deleted: boolean }>(
      adminRole.page.request,
      `/api/v1/projects/${project.id}/delete`,
    )
    expect(deleted.deleted).toBe(true)
    cleanupProjectIds.splice(cleanupProjectIds.indexOf(project.id), 1)
  } finally {
    if (adminRole) {
      await cleanupScenes(adminRole.page.request, cleanupLevel3Ids)
      await cleanupProjects(adminRole.page.request, cleanupProjectIds)
      await adminRole.context.close()
    }
  }
})
