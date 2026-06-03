import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AnnotationBatchManagement from '../../src/pages/annotation/AnnotationBatchManagement.vue'
import type { AnnotationBatchListItem } from '../../src/api/annotation'

const batch: AnnotationBatchListItem = {
  id: 1,
  batch_code: 'PRJ-20260522-0055.BATCH-20260527-2816',
  batch_name: '测试批次',
  project_id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  description: '测试描述',
  status: 'unpublished',
  status_label: '未发布',
  task_total: 100,
  annotated_count: 12,
  progress: 12,
  my_task_total: 20,
  my_annotated_count: 5,
  my_progress: 25,
  annotator_count: 2,
  sample_condition_count: 2,
  sample_conditions: [
    {
      id: 1,
      source_field_name: 'print_count',
      field_label: '打印张数',
      field_type: 'decimal',
      operator: '大于等于',
      filter_value: '1',
      filter_value_end: '',
      logic_relation: 'and',
      sort_order: 1,
    },
    {
      id: 2,
      source_field_name: 'pred_usage',
      field_label: '用途预测结果',
      field_type: 'string',
      operator: '不等于',
      filter_value: '预测失败',
      filter_value_end: '',
      logic_relation: '',
      sort_order: 2,
    },
  ],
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

const stubs = {
  'a-auto-complete': {
    props: ['value', 'placeholder', 'options'],
    emits: ['update:value'],
    template: '<input :value="value" :placeholder="placeholder" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-select': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template: '<select :value="value" :aria-label="placeholder" @change="$emit(\'update:value\', $event.target.value)"><slot /></select>',
  },
  'a-select-option': { props: ['value'], template: '<option :value="value"><slot /></option>' },
  'a-input': { template: '<input />' },
  'a-space': { template: '<span><slot /></span>' },
  'a-button': {
    props: ['disabled'],
    emits: ['click'],
    template: '<button type="button" :disabled="disabled" @click="$emit(\'click\', $event)"><slot name="icon" /><slot /></button>',
  },
  'a-tooltip': { template: '<span><slot /></span>' },
  'a-popover': { template: '<span><slot /><slot name="content" /></span>' },
  'a-progress': { props: ['percent'], template: '<div class="progress">{{ percent }}</div>' },
  'a-pagination': { template: '<nav>pagination</nav>' },
}

function mountPanel(overrides: Partial<AnnotationBatchListItem> = {}, propOverrides: Record<string, unknown> = {}) {
  return mount(AnnotationBatchManagement, {
    props: {
      filters: {},
      rows: [{ ...batch, ...overrides }],
      total: 1,
      page: 1,
      pageSize: 10,
      loading: false,
      emptyText: '暂无标注批次',
      statusOptions: [{ value: batch.status, label: batch.status_label }],
      createdByOptions: [{ value: batch.created_by, label: batch.created_by }],
      updatedByOptions: [{ value: batch.updated_by, label: batch.updated_by }],
      batchScope: 'all',
      canCreate: true,
      canPublish: true,
      canCompleteBatch: true,
      canCompletePersonal: true,
      canQuality: true,
      canClose: true,
      canDelete: true,
      currentUserId: 'mock-user-admin',
      isAdmin: true,
      ...propOverrides,
    },
    global: { stubs },
  })
}

describe('AnnotationBatchManagement', () => {
  it('renders creation time and progress entry in card row', () => {
    const wrapper = mountPanel()

    expect(wrapper.text()).toContain('创建信息')
    expect(wrapper.text()).toContain('管理员用户')
    expect(wrapper.text()).toContain('2026-05-27 18:31')
    expect(wrapper.text()).toContain('任务进度')
    expect(wrapper.text()).toContain('总任务进度')
    expect(wrapper.text()).toContain('我的任务进度')
    expect(wrapper.text()).toContain('12/100')
    expect(wrapper.text()).toContain('5/20')
    expect(wrapper.text()).toContain('标注人员数')
    expect(wrapper.text()).toContain('2 人')
    expect(wrapper.text()).toContain('样本条件')
    expect(wrapper.text()).toContain('2 条')
    expect(wrapper.text()).toContain('样本条数')
    expect(wrapper.text()).toContain('100 条')
    expect(wrapper.text()).toContain('完整表达式')
    expect(wrapper.text()).toContain('打印张数')
    expect(wrapper.text()).toContain('大于等于')
    expect(wrapper.text()).toContain('用途预测结果')
    expect(wrapper.text()).toContain('不等于')
    expect(wrapper.text()).toContain('BATCH-20260527-2816')
    expect(wrapper.text()).not.toContain('PRJ-20260522-0055.BATCH-20260527-2816')
    expect(wrapper.text()).not.toContain('所属项目')
    expect(wrapper.text()).not.toContain('任务总数')
  })

  it('uses existing batch filter options and fuzzy text inputs', async () => {
    const wrapper = mountPanel({}, {
      statusOptions: [{ value: 'in_progress', label: '进行中' }],
      createdByOptions: [{ value: '管理员用户', label: '管理员用户' }],
      updatedByOptions: [{ value: '运营人员用户', label: '运营人员用户' }],
    })

    const statusOptions = wrapper.find('select').findAll('option').map((option) => option.text())
    expect(statusOptions).toEqual(['进行中'])

    const inputs = wrapper.findAll('input')
    expect(inputs[0].attributes('placeholder')).toBe('选择或输入创建人')
    expect(inputs[1].attributes('placeholder')).toBe('选择或输入更新人')

    await inputs[0].setValue('管理')
    await inputs[1].setValue('运营')

    expect(wrapper.emitted('update:createdBy')?.[0]).toEqual(['管理'])
    expect(wrapper.emitted('update:updatedBy')?.[0]).toEqual(['运营'])
  })

  it('opens tasks by row click and summary by progress click', async () => {
    const wrapper = mountPanel()

    await wrapper.find('.annotation-batch-card-row').trigger('click')
    expect(wrapper.emitted('open-tasks')?.[0]).toEqual([batch])

    await wrapper.find('.annotation-batch-progress-card').trigger('click')
    expect(wrapper.emitted('open-assignment-summary')?.[0]).toEqual([batch])
  })

  it('shows complete action for an assigned non-admin user with personal complete permission', async () => {
    const assignedBatch = {
      ...batch,
      status: 'in_progress' as const,
      status_label: '进行中',
      created_by_id: 'mock-user-admin',
      my_task_total: 2,
    }
    const wrapper = mountPanel(assignedBatch, {
      canCompleteBatch: false,
      canCompletePersonal: true,
      currentUserId: 'mock-user-general',
      isAdmin: false,
    })

    const completeButton = wrapper.findAll('button').find((button) => button.text().includes('完成'))
    expect(completeButton?.exists()).toBe(true)
    expect(completeButton?.attributes('disabled')).toBeUndefined()

    await completeButton?.trigger('click')
    expect(wrapper.emitted('complete')?.[0]).toEqual([expect.objectContaining({ id: assignedBatch.id })])
  })

  it('hides complete action for non-owner users without assigned tasks', () => {
    const wrapper = mountPanel(
      { status: 'in_progress', status_label: '进行中', my_task_total: 0 },
      { canCompleteBatch: true, canCompletePersonal: true, currentUserId: 'mock-user-operator', isAdmin: false },
    )

    expect(wrapper.findAll('button').some((button) => button.text().includes('完成'))).toBe(false)
    expect(wrapper.find('.annotation-action-placeholder').exists()).toBe(true)
  })

  it('keeps the primary action slot when current status has no main action', () => {
    const wrapper = mountPanel({ status: 'closed', status_label: '已关闭' })

    expect(wrapper.find('.annotation-action-placeholder').exists()).toBe(true)
    expect(wrapper.findAll('button').map((button) => button.text())).toEqual(expect.arrayContaining(['任务', '删除']))
  })

  it('hides mutation buttons when the current role has no matching button permission', () => {
    const wrapper = mountPanel(
      { status: 'unpublished', status_label: '未发布' },
      { canPublish: false, canDelete: false },
    )

    const buttonTexts = wrapper.findAll('button').map((button) => button.text())
    expect(buttonTexts.some((text) => text.includes('发布'))).toBe(false)
    expect(buttonTexts.some((text) => text.includes('删除'))).toBe(false)
  })

  it('hides create entry when the current role has no create permission', () => {
    const wrapper = mountPanel({}, { canCreate: false })

    expect(wrapper.findAll('button').some((button) => button.text().includes('新建批次'))).toBe(false)
  })

  it('shows quality detail action for quality completed batches', async () => {
    const wrapper = mountPanel(
      { status: 'quality_completed', status_label: '质检完成' },
      { canQuality: false },
    )

    const detailButton = wrapper.findAll('button').find((button) => button.text().includes('详情'))
    expect(detailButton?.exists()).toBe(true)
    expect(detailButton?.attributes('disabled')).toBeUndefined()

    await detailButton?.trigger('click')
    expect(wrapper.emitted('quality-detail')?.[0]).toEqual([expect.objectContaining({ id: batch.id })])
  })

  it('shows rejected quality detail action in the top-right corner', async () => {
    const wrapper = mountPanel({ status: 'rejected', status_label: '已打回' })

    const detailButton = wrapper.find('.annotation-subtle-detail-action')
    expect(detailButton.exists()).toBe(true)
    expect(detailButton.text()).toContain('详情')

    await detailButton.trigger('click')
    expect(wrapper.emitted('quality-detail')?.[0]).toEqual([expect.objectContaining({ id: batch.id })])
  })

  it('hides close action without close entry permission', () => {
    const wrapper = mountPanel({ status: 'in_progress', status_label: '进行中' }, { canClose: false })

    expect(wrapper.findAll('button').some((button) => button.text().includes('关闭'))).toBe(false)
  })

  it('keeps close action visible for users with close entry permission', async () => {
    const wrapper = mountPanel(
      { status: 'in_progress', status_label: '进行中' },
      { canClose: true, currentUserId: 'mock-user-operator', isAdmin: false },
    )

    const closeButton = wrapper.findAll('button').find((button) => button.text().includes('关闭'))
    expect(closeButton?.exists()).toBe(true)

    await closeButton?.trigger('click')
    expect(wrapper.emitted('close')?.[0]).toEqual([expect.objectContaining({ id: batch.id })])
  })

  it('toggles batch list scope between all and mine', async () => {
    const wrapper = mountPanel()

    expect(wrapper.text()).toContain('当前：全部批次')

    const scopeButton = wrapper.findAll('button').find((button) => button.text().includes('查看我的'))
    expect(scopeButton?.exists()).toBe(true)

    await scopeButton?.trigger('click')
    expect(wrapper.emitted('batch-scope-change')?.[0]).toEqual(['mine'])

    const mineWrapper = mountPanel({}, { batchScope: 'mine' })
    expect(mineWrapper.text()).toContain('当前：我的批次')
    expect(mineWrapper.findAll('button').some((button) => button.text().includes('查看全部'))).toBe(true)
  })
})
