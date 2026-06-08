import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  downloadSceneCategoryImportTemplate,
  fetchSceneCategories,
  validateSceneCategoryImport,
  validateSceneCategoryImportFile,
  type ImportValidateResult,
  type SceneCategoryList,
} from '../../src/api/sceneCategories'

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

describe('scene category api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('builds list query params from filters', async () => {
    const fetchMock = mockFetch<SceneCategoryList>({ items: [], total: 0 })

    await fetchSceneCategories({
      projectId: 1,
      level1Name: '交易服务',
      level3Name: '物流',
      createdBy: '管理员用户',
      area: '中国大陆',
      page: 2,
      pageSize: 20,
    })

    const [url, options] = fetchMock.mock.calls[0]
    const decodedUrl = decodeURIComponent(String(url))
    expect(decodedUrl).toContain('/api/v1/scene-categories?')
    expect(decodedUrl).toContain('project_id=1')
    expect(decodedUrl).toContain('level_1_name=交易服务')
    expect(decodedUrl).toContain('level_3_name=物流')
    expect(decodedUrl).toContain('created_by=管理员用户')
    expect(decodedUrl).toContain('area=中国大陆')
    expect(decodedUrl).toContain('page=2')
    expect(decodedUrl).toContain('page_size=20')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts import rows to validation endpoint', async () => {
    const fetchMock = mockFetch<ImportValidateResult>({
      valid: true,
      import_batch_id: 'batch-1',
      errors: [],
      warnings: [],
      summary: { total: 1, valid: 1 },
    })

    await validateSceneCategoryImport(1, [
      {
        level_1_name: '交易服务',
        level_1_definition: '',
        level_2_name: '订单咨询',
        level_2_definition: '',
        level_3_name: '发票开具',
        level_3_definition: '发票咨询场景',
        keywords: '发票;开票',
        area: '中国大陆',
        remark: '',
      },
    ])

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/import-jobs/scene_category/validate?project_id=1')
    expect(options.method).toBe('POST')
    expect(options.credentials).toBe('include')
    expect(JSON.parse(String(options.body))).toMatchObject({
      rows: [{ level_3_name: '发票开具' }],
    })
  })

  it('uploads excel import file as multipart form data', async () => {
    const job = {
      import_batch_id: 'batch-1',
      job_code: 'batch-1',
      import_type: 'scene_category',
      import_type_label: '场景分类导入',
      project_id: 1,
      source_filename: 'scene_categories.xlsx',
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
    const file = new File(['xlsx'], 'scene_categories.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })

    await validateSceneCategoryImportFile(1, file)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/import-jobs/scene_category/validate-job?project_id=1')
    expect(options.method).toBe('POST')
    expect(options.credentials).toBe('include')
    expect(options.headers).toBeUndefined()
    expect(options.body).toBeInstanceOf(FormData)
  })

  it('downloads the scene category import template from the scene endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      blob: vi.fn().mockResolvedValue(new Blob(['scene-category-template'])),
    })
    vi.stubGlobal('fetch', fetchMock)

    await downloadSceneCategoryImportTemplate()

    expect(fetchMock).toHaveBeenCalledWith('/api/v1/import-jobs/scene_category/template', {
      credentials: 'include',
    })
  })
})
