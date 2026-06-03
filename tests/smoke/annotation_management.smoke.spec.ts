import { expect, test, type APIResponse, type Page } from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'
import { switchCurrentProject } from '../support/projectContext'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type ProjectOption = {
  id: number
  name: string
  status: string
}

type ProjectDetail = {
  id: number
  display_field_count: number
  annotation_item_count: number
  result_option_count: number
}

type AnnotationBatchList = {
  items: unknown[]
  total: number
}

async function unwrapOk<T>(response: APIResponse): Promise<T> {
  const body = (await response.json()) as ApiEnvelope<T>
  expect(response.ok(), `${response.url()} -> ${response.status()} ${body.code}: ${body.message}`).toBe(true)
  expect(body.code).toBe('OK')
  return body.data
}

async function findAnnotationReadyProjectId(page: Page): Promise<number> {
  const projects = await unwrapOk<ProjectOption[]>(await page.request.get('/api/v1/projects/options'))
  for (const project of projects.filter((item) => item.status === 'enabled')) {
    const detail = await unwrapOk<ProjectDetail>(await page.request.get(`/api/v1/projects/${project.id}`))
    if (
      detail.display_field_count > 0 &&
      detail.annotation_item_count > 0 &&
      detail.result_option_count > 0
    ) {
      return project.id
    }
  }
  throw new Error('没有找到可用于数据标注 smoke 的项目：需具备展示字段、标注项和标注结果枚举')
}

test('标注管理真实链路最小冒烟', async ({ page }) => {
  await loginByRealAuth(page, 'admin', '/annotation/batches')
  const projectId = await findAnnotationReadyProjectId(page)
  await switchCurrentProject(page, projectId, '/annotation/batches')
  await page.waitForLoadState('networkidle')

  await expect(page.getByText('数据标注')).toBeVisible()
  await expect(page.getByText('数据概览')).toBeVisible()
  await expect(page.getByText('标注管理')).toBeVisible()

  await page.goto('/annotation/overview')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('大盘数据', { exact: true })).toBeVisible()
  await expect(page.getByText('我的标注', { exact: true })).toBeVisible()

  await page.goto('/annotation/batches')
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('当前项目').first()).toBeVisible()
  const filterBand = page.locator('.annotation-filter-band')
  await expect(filterBand.getByText('批次状态', { exact: true })).toBeVisible()
  await expect(filterBand.getByText('创建人', { exact: true })).toBeVisible()
  await expect(filterBand.getByText('更新人', { exact: true })).toBeVisible()
  await expect(filterBand.getByText('关键词', { exact: true })).toBeVisible()
  await expect(page.locator('.scene-list-title strong').getByText('标注批次', { exact: true })).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条$/)).toBeVisible()
  await expect(page.getByRole('button', { name: /查看我的|查看全部/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /刷新/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /新建批次/ })).toBeVisible()

  const list = await unwrapOk<AnnotationBatchList>(
    await page.request.get(`/api/v1/annotation/batches?project_id=${projectId}`),
  )
  expect(Array.isArray(list.items)).toBe(true)

  await page.getByRole('button', { name: /新建批次/ }).click()
  const dialog = page.getByRole('dialog', { name: '新建标注批次' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('基础信息')).toBeVisible()
  await expect(dialog.getByText('样本筛选条件')).toBeVisible()
  await dialog.getByRole('button', { name: /取\s*消/ }).click()
  await expect(dialog).toHaveCount(0)
})
