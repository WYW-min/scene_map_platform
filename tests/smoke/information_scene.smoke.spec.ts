import { expect, test } from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type SceneCategoryList = {
  items: unknown[]
  total: number
}

type ProjectOption = {
  id: number
  name: string
  status: string
}

test('信息配置-场景信息真实链路最小冒烟', async ({ page }) => {
  await loginByRealAuth(page, 'admin', '/information/scenes')

  await expect(page.getByRole('button', { name: /新增场景分类/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /批量导入/ })).toBeVisible()
  await expect(page.getByText('场景分类路径')).toBeVisible()
  await expect(page.getByText(/^\d+ 条三级分类$/)).toBeVisible()
  await expect(page.getByText('所属项目').first()).toBeVisible()
  await expect(page.getByPlaceholder('一级分类')).toBeVisible()
  await expect(page.getByPlaceholder('二级分类')).toBeVisible()
  await expect(page.getByPlaceholder('三级分类')).toBeVisible()

  const listResponse = await page.request.get('/api/v1/scene-categories')
  const listBody = (await listResponse.json()) as ApiEnvelope<SceneCategoryList>
  expect(listResponse.ok()).toBe(true)
  expect(listBody.code).toBe('OK')
  expect(Array.isArray(listBody.data.items)).toBe(true)

  const projectResponse = await page.request.get('/api/v1/projects/options')
  const projectBody = (await projectResponse.json()) as ApiEnvelope<ProjectOption[]>
  expect(projectResponse.ok()).toBe(true)
  expect(projectBody.code).toBe('OK')
  expect(projectBody.data.every((item) => item.status === 'enabled')).toBe(true)

  await page.getByRole('button', { name: /新增场景分类/ }).click()

  const dialog = page.getByRole('dialog', { name: '新增场景分类' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('一级分类').first()).toBeVisible()
  await expect(dialog.getByText('二级分类').first()).toBeVisible()
  await expect(dialog.getByText('三级分类').first()).toBeVisible()
})
