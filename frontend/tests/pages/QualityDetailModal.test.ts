import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import QualityDetailModal from '../../src/pages/annotation/QualityDetailModal.vue'
import type { AnnotationBatchListItem, AnnotationQualityDetail } from '../../src/api/annotation'

const fetchAnnotationQualityDetailMock = vi.hoisted(() => vi.fn())

vi.mock('../../src/api/annotation', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../src/api/annotation')>()
  return {
    ...actual,
    fetchAnnotationQualityDetail: fetchAnnotationQualityDetailMock,
  }
})

vi.mock('../../src/utils/feedback', () => ({
  feedback: {
    error: vi.fn(),
  },
}))

const batch: AnnotationBatchListItem = {
  id: 8,
  batch_code: 'PRJ-20260522-0055.BATCH-20260528-0001',
  batch_name: '质检批次',
  project_id: 12,
  project_code: 'PRJ-20260522-0055',
  project_name: '场景地图',
  description: '',
  status: 'quality_completed',
  status_label: '质检完成',
  task_total: 2,
  annotated_count: 2,
  progress: 100,
  my_task_total: 0,
  my_annotated_count: 0,
  my_progress: 0,
  annotator_count: 1,
  sample_condition_count: 0,
  sample_conditions: [],
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-28T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-28T10:00:00',
  published_at: null,
  completed_at: '2026-05-28T11:00:00',
  quality_completed_at: '2026-05-28T12:00:00',
  closed_at: null,
}

const detail: AnnotationQualityDetail = {
  id: 1,
  batch_id: batch.id,
  batch_code: batch.batch_code,
  batch_status: 'quality_completed',
  display_fields: [
    {
      id: 1,
      source_field_name: 'scene_name',
      field_type: 'string',
      display_alias: '场景名称',
      sort_order: 1,
    },
  ],
  items: [
    {
      id: 21,
      task_code: 'PRJ-20260522-0055.BATCH-20260528-0001.TASK-0001',
      row_index: 1,
      current_handler_id: 'mock-user-ops',
      current_handler: '运营用户',
      status: 'annotated',
      status_label: '已标注',
      task_version: 1,
      sample_snapshot: { scene_name: '综合判断场景' },
      prediction_result: '',
      prediction_method: '',
      annotation_results: [
        {
          id: 31,
          annotation_item_id: 41,
          annotation_item_label: '是否命中',
          result_option_id: 51,
          result_code: 'hit',
          result_name: '命中',
          annotated_by_id: 'mock-user-ops',
          annotated_by: '运营用户',
          annotated_at: '2026-05-28T11:30:00',
          remark: '',
        },
      ],
      quality_decision: 'pass',
      quality_decision_label: '通过',
    },
  ],
  total: 2,
  quality_pass_rate: 50,
  reviewed_count: 2,
  pass_count: 1,
  fail_count: 1,
  quality_result: 'passed',
  quality_result_label: '质检通过',
  remark: '抽检通过',
  operated_by_id: 'mock-user-admin',
  operated_by: '管理员用户',
  operated_at: '2026-05-28T12:00:00',
}

const stubs = {
  CheckCircleOutlined: { template: '<span />' },
  CloseCircleOutlined: { template: '<span />' },
  OverflowTooltip: { props: ['content'], template: '<span>{{ content }}</span>' },
  'a-modal': {
    props: ['open', 'title'],
    emits: ['cancel'],
    template: '<section v-if="open"><h1>{{ title }}</h1><slot /></section>',
  },
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\', $event)"><slot /></button>',
  },
  'a-table': {
    template: '<div><slot /></div>',
  },
  'a-table-column': {
    data: () => ({ record: detail.items[0] }),
    template: '<div><slot :record="record" /></div>',
  },
  'a-tooltip': {
    template: '<span><slot /></span>',
  },
  'a-radio-group': {
    template: '<div><slot /></div>',
  },
  'a-radio': {
    template: '<label><slot /></label>',
  },
}

function mountModal() {
  return mount(QualityDetailModal, {
    props: {
      open: true,
      batch,
    },
    global: { stubs },
  })
}

describe('QualityDetailModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchAnnotationQualityDetailMock.mockResolvedValue(detail)
  })

  it('loads and renders quality result summary when opened', async () => {
    const wrapper = mountModal()
    await flushPromises()

    expect(fetchAnnotationQualityDetailMock).toHaveBeenCalledWith(batch.id)
    expect(wrapper.text()).toContain('质检结果')
    expect(wrapper.text()).toContain('批次ID')
    expect(wrapper.text()).toContain('质检包数量')
    expect(wrapper.text()).toContain('2 条')
    expect(wrapper.text()).toContain('已质检')
    expect(wrapper.text()).toContain('2 / 2')
    expect(wrapper.text()).toContain('质检合格率')
    expect(wrapper.text()).toContain('50.0%')
    expect(wrapper.text()).toContain('质检通过')
    expect(wrapper.text()).toContain('操作人：管理员用户')
    expect(wrapper.text()).toContain('备注：抽检通过')
  })

  it('uses the draggable display field layout in detail table', async () => {
    const wrapper = mountModal()
    await flushPromises()

    expect(wrapper.find('.annotation-quality-field.is-readonly').exists()).toBe(false)
    expect(wrapper.find('.annotation-quality-field-resizer').exists()).toBe(true)

    const grid = wrapper.find<HTMLElement>('.annotation-quality-sample-grid')
    expect(grid.attributes('style')).toContain('--annotation-quality-field-label-width: 132px')

    await wrapper.find('.annotation-quality-field-resizer').trigger('keydown', { key: 'ArrowRight' })
    expect(grid.attributes('style')).toContain('--annotation-quality-field-label-width: 140px')
  })
})
