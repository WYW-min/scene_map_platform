import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AnnotationBatchDetailPage from '../../src/pages/AnnotationBatchDetailPage.vue'

const apiMock = vi.hoisted(() => ({
  completeAnnotationAssignment: vi.fn(),
  completeAnnotationBatch: vi.fn(),
  fetchAnnotationBatchDetail: vi.fn(),
  fetchAnnotationBatchTasks: vi.fn(),
  fetchAnnotationTaskDetail: vi.fn(),
}))

const projectApiMock = vi.hoisted(() => ({
  fetchProjectOwners: vi.fn(),
}))

const routerMock = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
}))

const routeMock = vi.hoisted(() => ({
  params: { batchId: '8' },
  query: {} as Record<string, string>,
}))

const sessionStateMock = vi.hoisted(() => ({
  hasButton: vi.fn().mockReturnValue(true),
  sessionSnapshot: {
    value: {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-general', display_name: '通用角色用户' },
        roles: [{ code: 'general', name: '通用角色' }],
      },
    },
  },
}))

vi.mock('../../src/api/annotation', () => apiMock)
vi.mock('../../src/api/projects', () => projectApiMock)
vi.mock('../../src/session/sessionState', () => sessionStateMock)
vi.mock('vue-router', () => ({
  useRoute: () => routeMock,
  useRouter: () => routerMock,
}))

const batch = {
  id: 8,
  batch_code: 'PRJ-20260522-0055.BATCH-20260527-2816',
  batch_name: '分页校验批次',
  project_id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  description: '用于验证详情页布局',
  status: 'in_progress',
  status_label: '进行中',
  task_total: 100,
  annotated_count: 20,
  progress: 20,
  my_task_total: 12,
  my_annotated_count: 3,
  my_progress: 25,
  annotator_count: 3,
  sample_condition_count: 1,
  sample_conditions: [
    {
      id: 1,
      source_field_name: 'print_count',
      field_label: '打印张数',
      field_type: 'decimal',
      operator: '大于等于',
      filter_value: '1',
      filter_value_end: '',
      logic_relation: '',
      sort_order: 1,
    },
  ],
  conditions: [],
  task_summary: { total: 100, annotated: 20, unannotated: 80 },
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

const taskList = {
  total: 1,
  display_fields: [],
  items: [],
}

const stubs = {
  'a-button': {
    props: ['disabled'],
    emits: ['click'],
    template: '<button type="button" :disabled="disabled" @click="$emit(\'click\')"><slot /></button>',
  },
  'a-tooltip': { template: '<span><slot /></span>' },
  'a-popover': { template: '<span><slot /><slot name="content" /></span>' },
  'a-progress': { props: ['percent'], template: '<div class="progress">{{ percent }}</div>' },
  'a-space': { template: '<span><slot /></span>' },
  AnnotationTaskWorkbench: {
    props: ['taskList', 'canAnnotate', 'canTransfer', 'canComplete', 'taskScope', 'canToggleTaskScope'],
    emits: ['task-scope-change'],
    template:
      '<section class="workbench-stub" :data-can-annotate="String(canAnnotate)" :data-can-transfer="String(canTransfer)" :data-can-complete="String(canComplete)" :data-task-scope="taskScope" :data-can-toggle-task-scope="String(canToggleTaskScope)">标注工作台 {{ taskList?.total ?? 0 }}<button class="task-scope-toggle" type="button" @click="$emit(\'task-scope-change\', taskScope === \'mine\' ? \'all\' : \'mine\')">切换</button></section>',
  },
  TaskAnnotationModal: { template: '<div />' },
  TransferModal: { template: '<div />' },
  QualityDetailModal: { props: ['open'], template: '<div class="quality-detail-modal-stub" :data-open="String(open)" />' },
}

describe('AnnotationBatchDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    routeMock.params.batchId = '8'
    routeMock.query = {}
    sessionStateMock.hasButton.mockReturnValue(true)
    sessionStateMock.sessionSnapshot.value = {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-general', display_name: '通用角色用户' },
        roles: [{ code: 'general', name: '通用角色' }],
      },
    }
  })

  it('renders batch summary above the task workbench', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue(batch)
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    expect(apiMock.fetchAnnotationBatchDetail).toHaveBeenCalledWith(8)
    expect(apiMock.fetchAnnotationBatchTasks).toHaveBeenCalledWith(8, 1, 20, undefined, undefined, 'mine')
    expect(wrapper.text()).toContain('标注批次详情')
    expect(wrapper.text()).toContain('分页校验批次')
    expect(wrapper.text()).toContain('标注人员数')
    expect(wrapper.text()).toContain('3 人')
    expect(wrapper.text()).toContain('样本条件')
    expect(wrapper.text()).toContain('1 条')
    expect(wrapper.text()).toContain('样本条数')
    expect(wrapper.text()).toContain('100 条')
    expect(wrapper.text()).toContain('任务进度')
    expect(wrapper.text()).toContain('总任务进度')
    expect(wrapper.text()).toContain('我的任务进度')
    expect(wrapper.text()).toContain('20/100')
    expect(wrapper.text()).toContain('3/12')
    expect(wrapper.find('.workbench-stub').text()).toContain('标注工作台 1')
  })

  it.each([
    ['unpublished', true, false, false],
    ['in_progress', true, true, true],
    ['rejected', true, true, true],
    ['annotation_completed', false, false, false],
    ['quality_completed', false, false, false],
    ['closed', false, false, false],
  ])('passes action ability for %s batch status', async (status, expectedAnnotate, expectedTransfer, expectedComplete) => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-can-annotate')).toBe(String(expectedAnnotate))
    expect(workbench.attributes('data-can-transfer')).toBe(String(expectedTransfer))
    expect(workbench.attributes('data-can-complete')).toBe(String(expectedComplete))
  })

  it('allows assigned viewer to handle own tasks with personal task action buttons', async () => {
    sessionStateMock.hasButton.mockImplementation((code: string) =>
      [
        'button.annotation.annotate',
        'button.annotation.transfer',
        'button.annotation.assignment.complete',
      ].includes(code),
    )
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 2 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-can-annotate')).toBe('true')
    expect(workbench.attributes('data-can-transfer')).toBe('true')
    expect(workbench.attributes('data-can-complete')).toBe('true')
  })

  it('keeps action buttons disabled for viewer without assigned tasks', async () => {
    sessionStateMock.hasButton.mockReturnValue(false)
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 0 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-can-annotate')).toBe('false')
    expect(workbench.attributes('data-can-transfer')).toBe('false')
    expect(workbench.attributes('data-can-complete')).toBe('false')
  })

  it('allows owner to complete the whole batch without assigned personal tasks', async () => {
    sessionStateMock.hasButton.mockImplementation((code: string) => code === 'button.annotation.batch.complete')
    sessionStateMock.sessionSnapshot.value = {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-admin', display_name: '管理员用户' },
        roles: [{ code: 'operator', name: '运营人员' }],
      },
    }
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 0 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-can-complete')).toBe('true')
  })

  it('lets batch owner switch between all tasks and personal tasks', async () => {
    sessionStateMock.hasButton.mockReturnValue(false)
    sessionStateMock.sessionSnapshot.value = {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-admin', display_name: '管理员用户' },
        roles: [{ code: 'operator', name: '运营人员' }],
      },
    }
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 0 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-task-scope')).toBe('all')
    expect(workbench.attributes('data-can-toggle-task-scope')).toBe('true')
    expect(apiMock.fetchAnnotationBatchTasks).toHaveBeenLastCalledWith(8, 1, 20, undefined, undefined, 'all')

    await wrapper.find('.task-scope-toggle').trigger('click')
    await flushPromises()

    expect(apiMock.fetchAnnotationBatchTasks).toHaveBeenLastCalledWith(8, 1, 20, undefined, undefined, 'mine')
  })

  it('defaults to personal task scope for owner when opened from overview personal list', async () => {
    routeMock.query = { from: 'overview', task_scope: 'mine' }
    sessionStateMock.hasButton.mockReturnValue(false)
    sessionStateMock.sessionSnapshot.value = {
      authenticated: true,
      session: {
        user: { uid: 'mock-user-admin', display_name: '管理员用户' },
        roles: [{ code: 'operator', name: '运营人员' }],
      },
    }
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 4 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const workbench = wrapper.find('.workbench-stub')
    expect(workbench.attributes('data-task-scope')).toBe('mine')
    expect(workbench.attributes('data-can-toggle-task-scope')).toBe('true')
    expect(apiMock.fetchAnnotationBatchTasks).toHaveBeenLastCalledWith(8, 1, 20, undefined, undefined, 'mine')
  })

  it('renders rejected reason and rework round in batch detail', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({
      ...batch,
      status: 'rejected',
      status_label: '已打回',
      annotated_count: 0,
      progress: 0,
      reject_count: 1,
      latest_reject_reason: '质检发现结果不一致',
    })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('返工轮次 1')
    expect(wrapper.text()).toContain('打回原因')
    expect(wrapper.text()).toContain('质检发现结果不一致')
    const detailButton = wrapper.find('.annotation-subtle-detail-action')
    expect(detailButton.exists()).toBe(true)
    expect(detailButton.attributes('disabled')).toBeUndefined()

    await detailButton.trigger('click')
    expect(wrapper.find('.quality-detail-modal-stub').attributes('data-open')).toBe('true')
  })

  it('keeps overview mutation actions disabled while read-only detail actions remain clickable', async () => {
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue(batch)
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const returnButton = wrapper.findAll('button').find((button) => button.text().includes('返回'))
    const completeButton = wrapper.findAll('button').find((button) => button.text().includes('完成'))
    const deleteButton = wrapper.findAll('button').find((button) => button.text().includes('删除'))
    const closeButton = wrapper.find('.annotation-subtle-close-action')

    expect(returnButton?.attributes('disabled')).toBeUndefined()
    expect(completeButton?.attributes('disabled')).toBeDefined()
    expect(deleteButton?.attributes('disabled')).toBeDefined()
    expect(closeButton.text()).toContain('关闭')
    expect(closeButton.attributes('disabled')).toBeDefined()
  })

  it('hides detail mutation buttons without matching button permission', async () => {
    sessionStateMock.hasButton.mockImplementation((code: string) =>
      !['button.annotation.close', 'button.annotation.delete'].includes(code),
    )
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue(batch)
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    expect(wrapper.findAll('button').some((button) => button.text().includes('删除'))).toBe(false)
    expect(wrapper.find('.annotation-subtle-close-action').exists()).toBe(false)
  })

  it('hides disabled complete concept button when the role has no complete permission', async () => {
    sessionStateMock.hasButton.mockReturnValue(false)
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue({ ...batch, status: 'in_progress', my_task_total: 0 })
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    expect(wrapper.findAll('button').some((button) => button.text().includes('完成'))).toBe(false)
  })

  it('returns to annotation management when opened from annotation management', async () => {
    routeMock.query = { from: 'management' }
    apiMock.fetchAnnotationBatchDetail.mockResolvedValue(batch)
    apiMock.fetchAnnotationBatchTasks.mockResolvedValue(taskList)
    projectApiMock.fetchProjectOwners.mockResolvedValue([])

    const wrapper = mount(AnnotationBatchDetailPage, {
      global: { stubs },
    })
    await flushPromises()

    const backButton = wrapper.findAll('button').find((button) => button.text().includes('返回'))
    await backButton?.trigger('click')

    expect(routerMock.push).toHaveBeenCalledWith('/annotation/batches')
  })
})
