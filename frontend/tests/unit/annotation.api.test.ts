import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  countAnnotationQualityPackage,
  createAnnotationBatch,
  fetchAnnotationBatchAssignmentSummary,
  fetchAnnotationBatches,
  fetchAnnotationBatchTasks,
  fetchAnnotationQualityDetail,
  previewAnnotationBatchAssignment,
  publishAnnotationBatch,
  rejectAnnotationQuality,
  saveAnnotationQuality,
  transferAnnotationTasks,
  type AnnotationBatchList,
} from '../../src/api/annotation'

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

describe('annotation api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('builds batch list query params from filters', async () => {
    const fetchMock = mockFetch<AnnotationBatchList>({
      items: [],
      total: 0,
      status_options: [],
      created_by_options: [],
      updated_by_options: [],
    })

    await fetchAnnotationBatches({
      projectId: 12,
      status: 'in_progress',
      createdBy: '管理员用户',
      updatedBy: '运营人员用户',
      keyword: '批次',
      scope: 'mine',
      page: 2,
      pageSize: 20,
    })

    const [url, options] = fetchMock.mock.calls[0]
    const decodedUrl = decodeURIComponent(String(url))
    expect(decodedUrl).toContain('/api/v1/annotation/batches?')
    expect(decodedUrl).toContain('project_id=12')
    expect(decodedUrl).toContain('status=in_progress')
    expect(decodedUrl).toContain('created_by=管理员用户')
    expect(decodedUrl).toContain('updated_by=运营人员用户')
    expect(decodedUrl).toContain('keyword=批次')
    expect(decodedUrl).toContain('scope=mine')
    expect(decodedUrl).toContain('page=2')
    expect(decodedUrl).toContain('page_size=20')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts create batch payload to annotation endpoint', async () => {
    const fetchMock = mockFetch({ id: 1 })

    await createAnnotationBatch({
      project_id: 12,
      batch_name: '标注批次',
      description: '',
      limit_count: 100,
      conditions: [],
    })

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches')
    expect(options.method).toBe('POST')
    expect(JSON.parse(String(options.body))).toMatchObject({
      project_id: 12,
      batch_name: '标注批次',
      limit_count: 100,
    })
  })

  it('builds task list sort query params', async () => {
    const fetchMock = mockFetch({ items: [], total: 0, display_fields: [] })

    await fetchAnnotationBatchTasks(8, 2, 50, 'current_handler', 'desc')

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe(
      '/api/v1/annotation/batches/8/tasks?page=2&page_size=50&sort_field=current_handler&sort_order=desc',
    )
    expect(options).toEqual({ credentials: 'include' })
  })

  it('builds task list scope query params', async () => {
    const fetchMock = mockFetch({ items: [], total: 0, display_fields: [] })

    await fetchAnnotationBatchTasks(8, 1, 20, undefined, undefined, 'mine')

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/tasks?page=1&page_size=20&scope=mine')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts batch transfer task versions atomically', async () => {
    const fetchMock = mockFetch({ transferred_count: 2 })

    await transferAnnotationTasks(8, {
      target_user_id: 'mock-user-operator',
      target_user_name: '运营人员用户',
      tasks: [
        { task_id: 1, task_version: 2 },
        { task_id: 2, task_version: 1 },
      ],
    })

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/tasks/transfer')
    expect(JSON.parse(String(options.body))).toMatchObject({
      target_user_id: 'mock-user-operator',
      tasks: [
        { task_id: 1, task_version: 2 },
        { task_id: 2, task_version: 1 },
      ],
    })
  })

  it('fetches batch assignment summary', async () => {
    const fetchMock = mockFetch({ batch_id: 8, items: [] })

    await fetchAnnotationBatchAssignmentSummary(8)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/assignment-summary')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts assignment preview and publish plans with ordered assignments', async () => {
    const payload = {
      assignments: [
        {
          target_user_id: 'mock-user-operator',
          target_user_name: '运营人员用户',
          assign_count: 10,
          conditions: [],
        },
      ],
    }
    const previewMock = mockFetch({ batch_id: 8, items: [] })

    await previewAnnotationBatchAssignment(8, payload)

    let [url, options] = previewMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/assignment-preview')
    expect(JSON.parse(String(options.body))).toEqual(payload)

    const publishMock = mockFetch({ status: 'in_progress', assigned_count: 10, remaining_count: 0 })

    await publishAnnotationBatch(8, payload)

    ;[url, options] = publishMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/publish')
    expect(JSON.parse(String(options.body))).toEqual(payload)
  })

  it('posts quality package count payload', async () => {
    const fetchMock = mockFetch({ matched_count: 8, expected_count: 5 })
    const payload = { count: 5, conditions: [] }

    await countAnnotationQualityPackage(8, payload)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/quality/package-count')
    expect(JSON.parse(String(options.body))).toEqual(payload)
  })

  it('fetches quality detail by batch id', async () => {
    const fetchMock = mockFetch({ batch_id: 8, items: [], total: 0 })

    await fetchAnnotationQualityDetail(8)

    const [url, options] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/quality/detail')
    expect(options).toEqual({ credentials: 'include' })
  })

  it('posts quality pass and reject remarks', async () => {
    const saveMock = mockFetch({ status: 'quality_completed', status_label: '质检完成' })

    const reviews = [{ task_id: 10, decision: 'pass' as const }]

    await saveAnnotationQuality(8, '抽检通过', reviews)

    let [url, options] = saveMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/quality/save')
    expect(JSON.parse(String(options.body))).toEqual({ remark: '抽检通过', reviews })

    const rejectMock = mockFetch({ status: 'rejected', status_label: '已打回' })

    await rejectAnnotationQuality(8, '抽检不通过', reviews)

    ;[url, options] = rejectMock.mock.calls[0]
    expect(url).toBe('/api/v1/annotation/batches/8/quality/reject')
    expect(JSON.parse(String(options.body))).toEqual({ remark: '抽检不通过', reviews })
  })
})
