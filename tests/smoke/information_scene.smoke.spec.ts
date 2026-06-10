import { writeFile } from 'node:fs/promises'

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

  await expect(page.getByRole('button', { name: /快速创建/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /批量导入/ })).toBeVisible()
  await expect(page.getByText('场景分类列表')).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条三级分类$/)).toBeVisible()
  await expect(page.getByText('当前项目').first()).toBeVisible()
  await expect(page.getByText('请选择一级分类')).toBeVisible()
  await expect(page.getByText('请选择二级分类')).toBeVisible()
  await expect(page.getByText('请选择三级分类')).toBeVisible()
  await expect(page.getByText('请选择状态')).toBeVisible()
  await expect(page.getByRole('columnheader', { name: '一级分类', exact: true })).toBeVisible()
  await expect(page.getByRole('columnheader', { name: '二级分类', exact: true })).toBeVisible()
  await expect(page.getByRole('columnheader', { name: '三级分类', exact: true })).toBeVisible()
  await expect(page.getByRole('columnheader', { name: '状态', exact: true })).toBeVisible()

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

  await page.getByRole('button', { name: /快速创建/ }).click()

  const dialog = page.getByRole('dialog', { name: '新增场景分类' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('一级分类').first()).toBeVisible()
  await expect(dialog.getByText('二级分类').first()).toBeVisible()
  await expect(dialog.getByText('三级与补充').first()).toBeVisible()
})

test('信息配置-场景信息批量导入上传校验冒烟', async ({ page }, testInfo) => {
  await loginByRealAuth(page, 'admin', '/information/scenes')

  await page.getByRole('button', { name: /批量导入/ }).click()
  const importDialog = page.getByRole('dialog', { name: '批量导入场景分类' })
  await expect(importDialog).toBeVisible()

  const invalidImportFile = testInfo.outputPath('invalid_scene_categories.xlsx')
  await writeFile(invalidImportFile, 'not a real xlsx file')
  await importDialog.locator('input[type="file"]').setInputFiles(invalidImportFile)
  await expect(importDialog.getByText('文件已上传，点击下一步开始校验')).toBeVisible()

  await importDialog.getByRole('button', { name: '下一步' }).click()
  await expect(importDialog.getByText('待校验')).toBeVisible()

  await importDialog.getByRole('button', { name: '校验数据', exact: true }).click()
  await expect(importDialog.getByText('校验未通过')).toBeVisible()
  await expect(importDialog.getByText('校验提示信息')).toBeVisible()
  await expect(
    importDialog.getByText(/导入校验异常|Excel 文件解析失败|File is not a zip file/).first(),
  ).toBeVisible()
})
