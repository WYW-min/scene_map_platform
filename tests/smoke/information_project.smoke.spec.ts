import { expect, test } from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type DataSourceOption = {
  connection_code: string
  source_name: string
  source_identifier: string
  description: string
}

test('信息配置-项目信息真实链路最小冒烟', async ({ page }) => {
  await loginByRealAuth(page, 'admin')

  const createButton = page.getByRole('button', { name: /快速创建/ })
  await expect(createButton).toBeVisible()
  const filterRow = page.locator('.project-filter-row')
  await expect(filterRow.getByText('项目名称', { exact: true })).toBeVisible()
  await expect(filterRow.getByText('项目负责人', { exact: true })).toBeVisible()
  await expect(filterRow.getByText('创建人', { exact: true })).toBeVisible()
  await expect(filterRow.getByText('请选择或搜索项目名称')).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条$/)).toBeVisible()

  const dataSourceResponse = await page.request.get('/api/v1/projects/data-sources')
  const dataSourceBody = (await dataSourceResponse.json()) as ApiEnvelope<DataSourceOption[]>
  expect(dataSourceResponse.ok()).toBe(true)
  expect(dataSourceBody.code).toBe('OK')
  expect(dataSourceBody.data.length).toBeGreaterThan(0)
  expect(dataSourceBody.data[0].connection_code).toBeTruthy()

  await createButton.click()

  await expect(page.getByRole('dialog', { name: '新增项目信息' })).toBeVisible()
  await expect(page.getByText('基础信息', { exact: true })).toBeVisible()
  await expect(page.getByText('业务信息', { exact: true })).toBeVisible()
  await expect(page.getByText('依赖数据源', { exact: true })).toBeVisible()
})
