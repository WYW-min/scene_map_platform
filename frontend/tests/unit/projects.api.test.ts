import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  createProject,
  fetchDataSourceFields,
  fetchProjectOwners,
  fetchProjectOptions,
  fetchProjects,
  type ProjectList,
  type ProjectSavePayload,
} from '../../src/api/projects'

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

describe('project api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('builds list query params from filters and pagination', async () => {
    const fetchMock = mockFetch<ProjectList>({ items: [], total: 0 })

    await fetchProjects({
      projectName: '场景地图',
      ownerName: '运营人员用户',
      createdBy: 'system',
      status: 'enabled',
      page: 2,
      pageSize: 12,
    })

    const [url, options] = fetchMock.mock.calls[0]
    const decodedUrl = decodeURIComponent(String(url))
    expect(decodedUrl).toContain('/api/v1/projects?')
    expect(decodedUrl).toContain('project_name=场景地图')
    expect(decodedUrl).toContain('owner_name=运营人员用户')
    expect(decodedUrl).toContain('created_by=system')
    expect(decodedUrl).toContain('status=enabled')
    expect(decodedUrl).toContain('page=2')
    expect(decodedUrl).toContain('page_size=12')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('requests mock field catalog by source identifier', async () => {
    const fetchMock = mockFetch([])

    await fetchDataSourceFields('ODS_print_records')

    expect(fetchMock.mock.calls[0][0]).toBe(
      '/api/v1/projects/data-source-fields?source_identifier=ODS_print_records',
    )
  })

  it('requests project owner options from auth users endpoint', async () => {
    const fetchMock = mockFetch([])

    await fetchProjectOwners()

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/projects/owners')
  })

  it('requests enabled project options for global project context', async () => {
    const fetchMock = mockFetch([])

    await fetchProjectOptions()

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/projects/options')
  })

  it('posts project payload to create endpoint', async () => {
    const fetchMock = mockFetch({ id: 1 })
    const payload: ProjectSavePayload = {
      project_name: '自测项目',
      owner_id: '',
      owner_name: '运营人员用户',
      start_date: '2026-05-01',
      end_date: '2026-12-31',
      description: '',
      data_source: {
        connection_code: 'ck_local',
        source_name: 'ODS_print_records',
        source_identifier: 'ODS_print_records',
        description: '',
      },
      display_fields: [
        {
          source_field_name: 'device_id',
          field_type: 'string',
          display_alias: '设备 ID',
          sort_order: 1,
        },
      ],
      annotation_items: [
        {
          source_field_name: 'pred_industry',
          field_type: 'string',
          item_alias: '行业预测结果',
          sort_order: 1,
        },
      ],
      result_options: [{ result_name: '通过', result_code: 'pass', sort_order: 1 }],
    }

    await createProject(payload)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/projects')
    expect(options.method).toBe('POST')
    expect(options.credentials).toBe('include')
    expect(JSON.parse(String(options.body))).toMatchObject({
      project_name: '自测项目',
      data_source: { source_identifier: 'ODS_print_records' },
      display_fields: [{ source_field_name: 'device_id' }],
      annotation_items: [{ source_field_name: 'pred_industry' }],
    })
  })
})
