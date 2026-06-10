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
  owner_id: string
  owner_name: string
  description: string
  status: string
  data_source: {
    connection_code: string
    source_name: string
    source_identifier: string
    description: string
  }
}

type ProjectList = {
  items: ProjectDetail[]
  total: number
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

type RolePage = {
  context: BrowserContext
  page: Page
}

type ProjectActionVisibility = {
  create: boolean
  edit: boolean
  status: boolean
  delete: boolean
}

async function unwrapOk<T>(response: APIResponse): Promise<T> {
  const body = (await response.json()) as ApiEnvelope<T>
  expect(response.ok(), `${response.url()} -> ${response.status()}`).toBe(true)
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

async function postJson<T>(
  request: APIRequestContext,
  path: string,
  data?: unknown,
): Promise<T> {
  return unwrapOk<T>(await request.post(path, { data }))
}

async function patchJson<T>(
  request: APIRequestContext,
  path: string,
  data: unknown,
): Promise<T> {
  return unwrapOk<T>(await request.patch(path, { data }))
}

async function newRolePage(browser: Browser, roleCode: AuthRoleCode): Promise<RolePage> {
  const context = await browser.newContext()
  const page = await context.newPage()
  await loginByRealAuth(page, roleCode)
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
  throw new Error('ClickHouse 数据源没有可用于项目信息 E2E 的字段元信息')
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

async function cleanupProjects(request: APIRequestContext, projectIds: number[]) {
  const uniqueIds = [...new Set(projectIds)].reverse()
  for (const projectId of uniqueIds) {
    await request.post(`/api/v1/projects/${projectId}/disable`, { failOnStatusCode: false })
    await request.post(`/api/v1/projects/${projectId}/delete`, { failOnStatusCode: false })
  }
}

function projectCard(page: Page, projectName: string) {
  return page.locator('.project-card', {
    has: page.getByRole('button', { name: projectName }),
  }).first()
}

async function expectProjectActions(
  page: Page,
  projectName: string,
  visibility: ProjectActionVisibility,
) {
  await page.goto('/information/projects')
  const card = projectCard(page, projectName)
  await expect(card).toBeVisible()

  const createButton = page.getByRole('button', { name: /快速创建/ })
  if (visibility.create) {
    await expect(createButton).toBeVisible()
  } else {
    await expect(createButton).toHaveCount(0)
  }

  const editButton = card.getByRole('button', { name: '编辑' })
  if (visibility.edit) {
    await expect(editButton).toBeVisible()
  } else {
    await expect(editButton).toHaveCount(0)
  }

  const statusButton = card.getByRole('button', { name: /停用|启用/ })
  if (visibility.status) {
    await expect(statusButton).toBeVisible()
  } else {
    await expect(statusButton).toHaveCount(0)
  }

  const deleteButton = card.getByRole('button', { name: '删除项目' })
  if (visibility.delete) {
    await expect(deleteButton).toBeVisible()
  } else {
    await expect(deleteButton).toHaveCount(0)
  }
}

async function expectProjectDetailDialog(
  page: Page,
  project: ProjectDetail,
  payload: ProjectPayload,
) {
  await page.goto('/information/projects')
  await page.getByRole('button', { name: project.project_name }).click()
  const detailDialog = page.getByRole('dialog', { name: '项目详情' })
  await expect(detailDialog).toBeVisible()
  await expect(detailDialog.getByText(project.project_code)).toBeVisible()
  await expect(detailDialog.getByText(payload.owner_name)).toBeVisible()
  await expect(detailDialog.getByText(payload.data_source.source_identifier)).toBeVisible()
}

test('信息配置-项目信息真实链路覆盖通用角色、运营人员和管理员', async ({ browser }) => {
  const runId = Date.now()
  const adminProjectName = `PW管理员项目信息${runId}`
  const operatorProjectName = `PW运营项目信息${runId}`
  const cleanupIds: number[] = []
  let adminRole: RolePage | undefined

  try {
    adminRole = await newRolePage(browser, 'admin')
    const adminPayload = await buildProjectPayload(
      adminRole.page.request,
      adminProjectName,
      `Playwright 管理员项目信息提测自测 ${runId}`,
    )
    const adminProject = await postJson<ProjectDetail>(
      adminRole.page.request,
      '/api/v1/projects',
      adminPayload,
    )
    cleanupIds.push(adminProject.id)

    expect(adminProject.project_name).toBe(adminProjectName)
    expect(adminProject.status).toBe('enabled')
    expect(adminProject.data_source.source_identifier).toBe(adminPayload.data_source.source_identifier)

    const duplicate = await unwrapBusinessError(
      await adminRole.page.request.post('/api/v1/projects', { data: adminPayload }),
    )
    expect(duplicate.code).toBe('DUPLICATE')

    await expectProjectActions(adminRole.page, adminProjectName, {
      create: true,
      edit: true,
      status: true,
      delete: true,
    })
    await expectProjectDetailDialog(adminRole.page, adminProject, adminPayload)

    const generalRole = await newRolePage(browser, 'general')
    try {
      await expectProjectActions(generalRole.page, adminProjectName, {
        create: false,
        edit: false,
        status: false,
        delete: false,
      })
      await expectForbidden(
        await generalRole.page.request.post('/api/v1/projects', {
          data: {
            ...adminPayload,
            project_name: `PW通用越权项目信息${runId}`,
          },
        }),
      )
      await expectForbidden(
        await generalRole.page.request.post(`/api/v1/projects/${adminProject.id}/delete`),
      )
    } finally {
      await generalRole.context.close()
    }

    const operatorRole = await newRolePage(browser, 'operator')
    try {
      await expectProjectActions(operatorRole.page, adminProjectName, {
        create: true,
        edit: true,
        status: true,
        delete: false,
      })
      const operatorPayload = await buildProjectPayload(
        operatorRole.page.request,
        operatorProjectName,
        `Playwright 运营人员项目信息提测自测 ${runId}`,
      )
      const operatorProject = await postJson<ProjectDetail>(
        operatorRole.page.request,
        '/api/v1/projects',
        operatorPayload,
      )
      cleanupIds.push(operatorProject.id)

      const updated = await patchJson<ProjectDetail>(
        operatorRole.page.request,
        `/api/v1/projects/${operatorProject.id}`,
        {
          ...operatorPayload,
          description: `${operatorPayload.description} - updated`,
        },
      )
      expect(updated.description).toContain('updated')

      const disabled = await postJson<{ status: string }>(
        operatorRole.page.request,
        `/api/v1/projects/${operatorProject.id}/disable`,
      )
      expect(disabled.status).toBe('disabled')

      const enabled = await postJson<{ status: string }>(
        operatorRole.page.request,
        `/api/v1/projects/${operatorProject.id}/enable`,
      )
      expect(enabled.status).toBe('enabled')

      await expectForbidden(
        await operatorRole.page.request.post(`/api/v1/projects/${operatorProject.id}/delete`),
      )
    } finally {
      await operatorRole.context.close()
    }

    const adminDisabled = await postJson<{ status: string }>(
      adminRole.page.request,
      `/api/v1/projects/${adminProject.id}/disable`,
    )
    expect(adminDisabled.status).toBe('disabled')

    const deleted = await postJson<{ deleted: boolean }>(
      adminRole.page.request,
      `/api/v1/projects/${adminProject.id}/delete`,
    )
    expect(deleted.deleted).toBe(true)
    cleanupIds.splice(cleanupIds.indexOf(adminProject.id), 1)

    const listAfterDelete = await getJson<ProjectList>(
      adminRole.page.request,
      `/api/v1/projects?project_name=${encodeURIComponent(adminProjectName)}`,
    )
    expect(listAfterDelete.total).toBe(0)
  } finally {
    if (adminRole) {
      await cleanupProjects(adminRole.page.request, cleanupIds)
      await adminRole.context.close()
    }
  }
})
