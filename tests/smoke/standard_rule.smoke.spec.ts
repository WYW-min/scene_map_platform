import { writeFile } from 'node:fs/promises'

import { expect, test } from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'

type ApiEnvelope<T> = {
  code: string
  message: string
  data: T
}

type RuleList = {
  items: unknown[]
  total: number
}

type RuleProject = {
  id: number
  name: string
  status: string
}

test('标准规则库真实链路最小冒烟', async ({ page }) => {
  await loginByRealAuth(page, 'admin', '/standard-library')

  await expect(page.getByText('标准规则列表')).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条标准规则$/)).toBeVisible()
  await expect(page.getByText('当前项目').first()).toBeVisible()
  await expect(page.getByText('请选择一级分类')).toBeVisible()
  await expect(page.getByText('请选择二级分类')).toBeVisible()
  await expect(page.getByText('请选择三级分类')).toBeVisible()
  await expect(page.getByRole('button', { name: /快速创建/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /批量导入/ })).toBeVisible()

  const listResponse = await page.request.get('/api/v1/rules')
  const listBody = (await listResponse.json()) as ApiEnvelope<RuleList>
  expect(listResponse.ok()).toBe(true)
  expect(listBody.code).toBe('OK')
  expect(Array.isArray(listBody.data.items)).toBe(true)

  const projectResponse = await page.request.get('/api/v1/rules/projects')
  const projectBody = (await projectResponse.json()) as ApiEnvelope<RuleProject[]>
  expect(projectResponse.ok()).toBe(true)
  expect(projectBody.code).toBe('OK')
  expect(projectBody.data.every((item) => item.status === 'enabled')).toBe(true)
})

test('标准规则库批量导入上传校验冒烟', async ({ page }, testInfo) => {
  await loginByRealAuth(page, 'admin', '/standard-library')

  await page.getByRole('button', { name: /批量导入/ }).click()
  const importDialog = page.getByRole('dialog', { name: '批量导入标准规则' })
  await expect(importDialog).toBeVisible()

  const invalidImportFile = testInfo.outputPath('invalid_standard_rules.xlsx')
  await writeFile(invalidImportFile, 'not a real xlsx file')
  await importDialog.locator('input[type="file"]').setInputFiles(invalidImportFile)
  await expect(importDialog.getByText('文件已上传，点击下一步开始校验')).toBeVisible()

  await importDialog.getByRole('button', { name: '下一步' }).click()
  await expect(importDialog.getByText('待校验')).toBeVisible()

  await importDialog.getByRole('button', { name: '校验数据', exact: true }).click()
  await expect(importDialog.getByText('校验失败')).toBeVisible()
  await expect(importDialog.getByText('校验错误信息')).toBeVisible()
  await expect(importDialog.getByText(/Excel 文件解析失败|File is not a zip file/)).toBeVisible()
})
