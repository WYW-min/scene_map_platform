import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  downloadStandardRuleImportTemplate,
  fetchStandardRuleFilterOptions,
  fetchStandardRules,
  validateStandardRuleImportFile,
  validateStandardRuleImportRows,
  type StandardRuleImportValidateResult,
  type StandardRuleList,
} from '../../src/api/standardRules'

function mockFetch<T>(data: T) {
  const fetchMock = vi.fn().mockResolvedValue({
    json: vi.fn().mockResolvedValue({
      code: 'OK',
      message: 'success',
      data,
      request_id: 'test-request',
    }),
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('standard rules api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('builds list query params from filters', async () => {
    const fetchMock = mockFetch<StandardRuleList>({ items: [], total: 0 })

    await fetchStandardRules({
      projectId: 1,
      level1Id: 11,
      level2Id: 22,
      level3Id: 33,
      area: '中国大陆',
      status: 'active',
      createdBy: '管理员用户',
      keyword: '物流',
      page: 2,
      pageSize: 10,
    })

    const [url, options] = fetchMock.mock.calls[0]
    const decodedUrl = decodeURIComponent(String(url))
    expect(decodedUrl).toContain('/api/v1/rules?')
    expect(decodedUrl).toContain('project_id=1')
    expect(decodedUrl).toContain('level_1_id=11')
    expect(decodedUrl).toContain('level_2_id=22')
    expect(decodedUrl).toContain('level_3_id=33')
    expect(decodedUrl).toContain('area=中国大陆')
    expect(decodedUrl).toContain('status=active')
    expect(decodedUrl).toContain('created_by=管理员用户')
    expect(decodedUrl).toContain('keyword=物流')
    expect(decodedUrl).toContain('page=2')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('fetches lightweight filter options without requesting rule list pages', async () => {
    const fetchMock = mockFetch({
      rule_names: [],
      created_by: [],
      statuses: [],
      category_paths: [],
    })

    await fetchStandardRuleFilterOptions(1)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/rules/filter-options?project_id=1')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts edited import rows to validation endpoint', async () => {
    const fetchMock = mockFetch<StandardRuleImportValidateResult>({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      rows: [],
      summary: { total: 2, valid: 2 },
    })

    await validateStandardRuleImportRows(1, [
      {
        project_id: 1,
        level_1_name: '交易服务',
        level_2_name: '订单咨询',
        level_3_name: '物流进度查询',
        rule_name: '物流规则',
        rule_type: '确定性',
        item_order: 1,
        source_field_name: 'print_content',
        operator: '包含',
        compare_value: '物流',
        weight: 100,
        logic_relation: '',
        reference_text: '标准规则级备注',
      },
    ])

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/import-jobs/standard_rule/validate?project_id=1')
    expect(options.method).toBe('POST')
    expect(JSON.parse(String(options.body))).toMatchObject({
      rows: [{ rule_name: '物流规则', source_field_name: 'print_content' }],
    })
  })

  it('uploads excel import file as multipart form data', async () => {
    const job = {
      import_batch_id: 'batch-1',
      job_code: 'batch-1',
      import_type: 'standard_rule',
      import_type_label: '标准规则导入',
      project_id: 1,
      source_filename: 'standard_rules.xlsx',
      status: 'validated',
      status_label: '校验通过',
      total_rows: 1,
      valid_rows: 1,
      processed_rows: 0,
      succeeded_rows: 0,
      error_count: 0,
      warning_count: 0,
      progress_percent: 0,
      message: '导入校验通过，等待写入',
      errors: [],
      warnings: [],
      summary: { total: 1, valid: 1, processed: 0, succeeded: 0 },
      result_summary: {},
    }
    const fetchMock = vi.fn().mockResolvedValue({
      json: vi.fn().mockResolvedValue({
        code: 'OK',
        message: 'success',
        data: job,
        request_id: 'test-request',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)
    const file = new File(['xlsx'], 'standard_rules.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })

    await validateStandardRuleImportFile(1, file)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/import-jobs/standard_rule/validate-job?project_id=1')
    expect(options.method).toBe('POST')
    expect(options.credentials).toBe('include')
    expect(options.headers).toBeUndefined()
    expect(options.body).toBeInstanceOf(FormData)
  })

  it('downloads the standard rule import template from the rules endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      blob: vi.fn().mockResolvedValue(new Blob(['standard-rule-template'])),
    })
    vi.stubGlobal('fetch', fetchMock)

    await downloadStandardRuleImportTemplate()

    expect(fetchMock).toHaveBeenCalledWith('/api/v1/import-jobs/standard_rule/template', {
      credentials: 'include',
    })
  })
})
