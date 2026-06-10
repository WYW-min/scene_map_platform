import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AnnotationPage from '../../src/pages/AnnotationPage.vue'

const apiMock = vi.hoisted(() => ({
  closeAnnotationBatch: vi.fn(),
  completeAnnotationAssignment: vi.fn(),
  completeAnnotationBatch: vi.fn(),
  deleteAnnotationBatch: vi.fn(),
  fetchAnnotationBatchDetail: vi.fn(),
  fetchAnnotationBatchAssignmentSummary: vi.fn(),
  fetchAnnotationBatches: vi.fn(),
  fetchAnnotationOverview: vi.fn(),
}))

const projectApiMock = vi.hoisted(() => ({
  fetchProjectDetail: vi.fn(),
  fetchProjectOwners: vi.fn(),
}))

const modalConfirmMock = vi.hoisted(() => vi.fn())

const routerMock = vi.hoisted(() => ({
  push: vi.fn(),
}))

vi.mock('../../src/api/annotation', () => apiMock)
vi.mock('../../src/api/projects', () => projectApiMock)
vi.mock('../../src/utils/feedback', () => ({
  feedback: {
    success: vi.fn(),
    warning: vi.fn(),
    error: vi.fn(),
  },
}))
vi.mock('../../src/session/projectContext', async () => {
  const { ref } = await import('vue')
  return {
    currentProjectId: ref(12),
    hasCurrentProject: ref(true),
    loadProjectContext: vi.fn(),
  }
})
vi.mock('../../src/session/sessionState', () => ({
  hasButton: vi.fn().mockReturnValue(true),
  sessionSnapshot: {
    value: {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-admin', display_name: '管理员用户' },
        roles: [{ code: 'admin', name: '管理员' }],
      },
    },
  },
}))
vi.mock('vue-router', () => ({
  useRoute: () => ({ query: {} }),
  useRouter: () => routerMock,
}))
vi.mock('ant-design-vue', () => ({
  Modal: {
    confirm: modalConfirmMock,
  },
}))

const batch = {
  id: 8,
  batch_code: 'PRJ-20260522-0055.BATCH-20260527-2816',
  batch_name: '局部刷新批次',
  project_id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  description: '',
  status: 'in_progress',
  status_label: '进行中',
  task_total: 10,
  annotated_count: 8,
  progress: 80,
  my_task_total: 2,
  my_annotated_count: 1,
  my_progress: 50,
  annotator_count: 1,
  sample_condition_count: 0,
  sample_conditions: [],
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-27T10:31:26',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-27T10:32:26',
  published_at: null,
  completed_at: null,
  quality_completed_at: null,
  closed_at: null,
}

const projectDetail = {
  id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  owner_id: 'mock-user-admin',
  owner_name: '管理员用户',
  start_date: '2026-05-01',
  end_date: '2026-12-31',
  description: '',
  status: 'active',
  status_label: '启用',
  data_source_name: null,
  data_source_identifier: null,
  display_field_count: 0,
  annotation_item_count: 0,
  result_option_count: 0,
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-27T10:31:26',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-27T10:32:26',
  data_source: {
    id: 1,
    connection_code: 'ck_local',
    source_name: '',
    source_identifier: '',
    description: '',
  },
  display_fields: [],
  annotation_items: [],
  result_options: [],
}

const stubs = {
  ModuleWelcomeHeader: { template: '<header />' },
  AnnotationOverviewPanel: {
    emits: ['open-batch'],
    template:
      '<section><button class="overview-open-mine" type="button" @click="$emit(\'open-batch\', 8, \'mine\')">我的批次</button></section>',
  },
  BatchAssignmentSummaryModal: { template: '<div />' },
  BatchCreateModal: { template: '<div />' },
  BatchPublishModal: {
    props: ['open', 'batch'],
    emits: ['published'],
    template:
      '<section><button v-if="open" class="publish-changed" type="button" @click="$emit(\'published\', batch.id)">确认发布</button></section>',
  },
  QualityDetailModal: { template: '<div />' },
  QualityModal: {
    props: ['open', 'batch'],
    emits: ['changed'],
    template:
      '<section><button v-if="open" class="quality-changed" type="button" @click="$emit(\'changed\', batch.id)">质检完成</button></section>',
  },
  AnnotationBatchManagement: {
    props: ['rows', 'batchScope'],
    emits: ['complete', 'quality', 'publish', 'close', 'delete', 'batch-scope-change'],
    template:
      '<section><span class="row-status">{{ rows[0]?.status_label }}</span><span class="batch-scope">{{ batchScope }}</span><button class="scope-toggle" type="button" @click="$emit(\'batch-scope-change\', batchScope === \'mine\' ? \'all\' : \'mine\')">范围</button><button class="complete" type="button" @click="$emit(\'complete\', rows[0])">完成</button><button class="quality-open" type="button" @click="$emit(\'quality\', rows[0])">质检</button><button class="publish-open" type="button" @click="$emit(\'publish\', rows[0])">发布</button><button class="close" type="button" @click="$emit(\'close\', rows[0])">关闭</button><button class="delete" type="button" @click="$emit(\'delete\', rows[0])">删除</button></section>',
  },
  'a-tabs': { template: '<div><slot /></div>' },
  'a-tab-pane': { template: '<section><slot /></section>' },
}

function mountPage(mode: 'overview' | 'management' = 'management') {
  return mount(AnnotationPage, {
    props: { mode },
    global: { stubs },
  })
}

describe('AnnotationPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiMock.fetchAnnotationBatches.mockResolvedValue({ items: [batch], total: 1 })
    apiMock.fetchAnnotationOverview.mockResolvedValue({})
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, conditions: [], task_summary: { total: 10, annotated: 8, unannotated: 2 } })
    apiMock.completeAnnotationBatch.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { batch_completed: true, status: 'annotation_completed' },
    })
    apiMock.closeAnnotationBatch.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { status: 'closed', status_label: '已关闭' },
    })
    apiMock.deleteAnnotationBatch.mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { deleted: true, delete_mode: 'soft' },
    })
    projectApiMock.fetchProjectDetail.mockResolvedValue(projectDetail)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])
  })

  it('updates only the current batch row after completing annotation', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValueOnce({
      ...batch,
      status: 'annotation_completed',
      status_label: '标注完成',
      progress: 100,
      conditions: [],
      task_summary: { total: 10, annotated: 10, unannotated: 0 },
    })
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.complete').trigger('click')
    await modalConfirmMock.mock.calls[0][0].onOk()
    await flushPromises()

    expect(apiMock.completeAnnotationBatch).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatchDetail).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenCalledTimes(2)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith({ projectId: 12, page: 1, pageSize: 1 })
    expect(wrapper.find('.row-status').text()).toBe('标注完成')
  })

  it('updates only the current batch row after quality modal changes', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValueOnce({
      ...batch,
      status: 'quality_completed',
      status_label: '质检完成',
      conditions: [],
      task_summary: { total: 10, annotated: 10, unannotated: 0 },
    })
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.quality-open').trigger('click')
    await flushPromises()
    await wrapper.find('.quality-changed').trigger('click')
    await flushPromises()

    expect(apiMock.fetchAnnotationBatchDetail).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenCalledTimes(2)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith({ projectId: 12, page: 1, pageSize: 1 })
    expect(wrapper.find('.row-status').text()).toBe('质检完成')
  })

  it('updates only the current batch row after publish modal changes', async () => {
    apiMock.fetchAnnotationBatches.mockResolvedValueOnce({
      items: [{ ...batch, status: 'unpublished', status_label: '未发布' }],
      total: 1,
    })
    apiMock.fetchAnnotationBatchDetail.mockResolvedValueOnce({
      ...batch,
      status: 'in_progress',
      status_label: '进行中',
      conditions: [],
      task_summary: { total: 10, annotated: 0, unannotated: 10 },
    })
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.publish-open').trigger('click')
    await flushPromises()
    await wrapper.find('.publish-changed').trigger('click')
    await flushPromises()

    expect(apiMock.fetchAnnotationBatchDetail).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenCalledTimes(2)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith({ projectId: 12, page: 1, pageSize: 1 })
    expect(wrapper.find('.row-status').text()).toBe('进行中')
  })

  it('updates only the current batch row after closing a batch', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValueOnce({
      ...batch,
      status: 'closed',
      status_label: '已关闭',
      conditions: [],
      task_summary: { total: 10, annotated: 8, unannotated: 2 },
    })
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.close').trigger('click')
    await modalConfirmMock.mock.calls[0][0].onOk()
    await flushPromises()

    expect(apiMock.closeAnnotationBatch).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatchDetail).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenCalledTimes(2)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith({ projectId: 12, page: 1, pageSize: 1 })
    expect(wrapper.find('.row-status').text()).toBe('已关闭')
  })

  it('removes only the current batch row after deleting a batch', async () => {
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.delete').trigger('click')
    await modalConfirmMock.mock.calls[0][0].onOk()
    await flushPromises()

    expect(apiMock.deleteAnnotationBatch).toHaveBeenCalledWith(batch.id)
    expect(apiMock.fetchAnnotationBatchDetail).not.toHaveBeenCalled()
    expect(apiMock.fetchAnnotationBatches).toHaveBeenCalledTimes(2)
    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith({ projectId: 12, page: 1, pageSize: 1 })
    expect(wrapper.find('.row-status').text()).toBe('')
  })

  it('reloads batch list with mine scope when scope toggle changes', async () => {
    const wrapper = mountPage()
    await flushPromises()

    await wrapper.find('.scope-toggle').trigger('click')
    await flushPromises()

    expect(apiMock.fetchAnnotationBatches).toHaveBeenLastCalledWith(
      expect.objectContaining({ projectId: 12, scope: 'mine', page: 1, pageSize: 10 }),
    )
    expect(wrapper.find('.batch-scope').text()).toBe('mine')
  })

  it('opens overview batch detail with personal task scope', async () => {
    const wrapper = mountPage('overview')
    await flushPromises()

    await wrapper.find('.overview-open-mine').trigger('click')

    expect(routerMock.push).toHaveBeenCalledWith({
      path: '/annotation/batches/8',
      query: { from: 'overview', task_scope: 'mine' },
    })
  })
})
