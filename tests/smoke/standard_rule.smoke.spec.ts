import { writeFile } from 'node:fs/promises'

import { expect, test, type Page } from '../playwright'
import { loginByRealAuth } from '../support/iamAuth'
import { switchCurrentProject } from '../support/projectContext'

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

type RuleCategoryPath = {
  level_3_id: number
}

type RuleFieldCandidate = {
  source_field_name: string
}

async function getApiData<T>(page: Page, path: string): Promise<T> {
  const response = await page.request.get(path)
  const body = (await response.json()) as ApiEnvelope<T>
  expect(response.ok()).toBe(true)
  expect(body.code).toBe('OK')
  return body.data
}

async function findImportReadyProjectId(page: Page): Promise<number> {
  const projects = await getApiData<RuleProject[]>(page, '/api/v1/projects/options')
  for (const project of projects.filter((item) => item.status === 'enabled')) {
    const categoryPaths = await getApiData<RuleCategoryPath[]>(
      page,
      `/api/v1/rules/category-paths?project_id=${project.id}`,
    )
    const fieldCandidates = await getApiData<RuleFieldCandidate[]>(
      page,
      `/api/v1/rules/field-candidates?project_id=${project.id}`,
    )
    if (categoryPaths.length > 0 && fieldCandidates.length > 0) {
      return project.id
    }
  }
  throw new Error('没有找到可用于标准规则导入 smoke 的项目：需同时具备三级分类和数据源字段')
}

async function switchToImportReadyProject(page: Page, projectId: number) {
  const waitCategoryPaths = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/rules/category-paths?project_id=${projectId}`) && response.ok(),
  )
  const waitFieldCandidates = page.waitForResponse((response) =>
    response.url().includes(`/api/v1/rules/field-candidates?project_id=${projectId}`) &&
    response.ok(),
  )
  await switchCurrentProject(page, projectId, '/standard-library')
  await Promise.all([waitCategoryPaths, waitFieldCandidates])
  await page.waitForLoadState('networkidle')
}

function standardRuleToolbar(page: Page) {
  return page.locator('.rule-list-toolbar')
}

test('标准规则库真实链路最小冒烟', async ({ page }) => {
  await loginByRealAuth(page, 'admin', '/standard-library')

  const toolbar = standardRuleToolbar(page)
  await expect(page.getByText('规则列表')).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条标准规则$/)).toBeVisible()
  await expect(page.getByText('当前项目').first()).toBeVisible()
  await expect(page.getByText('请选择一级分类')).toBeVisible()
  await expect(page.getByText('请选择二级分类')).toBeVisible()
  await expect(page.getByText('请选择三级分类')).toBeVisible()
  await expect(toolbar.getByRole('button', { name: /快速创建/ })).toBeVisible()
  await expect(toolbar.getByRole('button', { name: /批量导入/ })).toBeVisible()

  const projectResponse = await page.request.get('/api/v1/projects/options')
  const projectBody = (await projectResponse.json()) as ApiEnvelope<RuleProject[]>
  expect(projectResponse.ok()).toBe(true)
  expect(projectBody.code).toBe('OK')
  expect(projectBody.data.length).toBeGreaterThan(0)
  expect(projectBody.data.every((item) => item.status === 'enabled')).toBe(true)

  const listResponse = await page.request.get(`/api/v1/rules?project_id=${projectBody.data[0].id}`)
  const listBody = (await listResponse.json()) as ApiEnvelope<RuleList>
  expect(listResponse.ok()).toBe(true)
  expect(listBody.code).toBe('OK')
  expect(Array.isArray(listBody.data.items)).toBe(true)
})

test('标准规则库批量导入上传校验冒烟', async ({ page }, testInfo) => {
  await loginByRealAuth(page, 'admin', '/standard-library')
  const projectId = await findImportReadyProjectId(page)
  await switchToImportReadyProject(page, projectId)

  await expect(page.getByText('规则列表')).toBeVisible()
  await expect(page.getByText(/^共 \d+ 条标准规则$/)).toBeVisible()
  await standardRuleToolbar(page).getByRole('button', { name: /批量导入/ }).click()
  const importDialog = page.getByRole('dialog', { name: '批量导入标准规则' })
  await expect(importDialog).toBeVisible()

  const invalidImportFile = testInfo.outputPath('invalid_standard_rules.xlsx')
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
