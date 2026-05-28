import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import TaskAnnotationModal from '../../src/pages/annotation/TaskAnnotationModal.vue'
import type { AnnotationTaskDetail } from '../../src/api/annotation'

vi.mock('../../src/api/annotation', () => ({
  saveAnnotationTask: vi.fn(),
}))

const task: AnnotationTaskDetail = {
  id: 10,
  task_code: 'PRJ-20260522-0055.BATCH-20260527-0001.TASK-20260527-0003',
  row_index: 3,
  current_handler_id: 'mock-user-admin',
  current_handler: '管理员用户',
  status: 'unannotated',
  status_label: '未标注',
  task_version: 1,
  sample_snapshot: {
    pred_industry: '打印设备',
    pred_scene: '耗材咨询',
  },
  prediction_result: '',
  prediction_method: '',
  annotation_items: [
    {
      id: 1,
      source_field_name: 'pred_industry',
      field_type: 'string',
      item_alias: '行业预测结果',
      sort_order: 1,
    },
    {
      id: 2,
      source_field_name: 'pred_scene',
      field_type: 'string',
      item_alias: '场景预测结果',
      sort_order: 2,
    },
  ],
  result_options: [
    { id: 1, result_name: '通过', result_code: 'pass', sort_order: 1 },
    { id: 2, result_name: '放过', result_code: 'skip', sort_order: 2 },
    { id: 3, result_name: '不通过', result_code: 'fail', sort_order: 3 },
  ],
  current_results: [],
}

const stubs = {
  'a-drawer': {
    props: ['open', 'title'],
    template: '<section v-if="open"><h1>{{ title }}</h1><slot /><footer><slot name="footer" /></footer></section>',
  },
  'a-button': { template: '<button><slot /></button>' },
  'a-radio-group': { template: '<div class="radio-group"><slot /></div>' },
  'a-radio': { props: ['value'], template: '<label class="radio-option"><slot /></label>' },
}

describe('TaskAnnotationModal', () => {
  it('renders annotation items as sample-value cards with radio options', () => {
    const wrapper = mount(TaskAnnotationModal, {
      props: {
        open: true,
        task,
      },
      global: { stubs },
    })

    expect(wrapper.text()).toContain('标注任务 TASK-20260527-0003')
    expect(wrapper.text()).toContain('行业预测结果')
    expect(wrapper.text()).toContain('打印设备')
    expect(wrapper.text()).toContain('场景预测结果')
    expect(wrapper.text()).toContain('耗材咨询')
    expect(wrapper.findAll('.radio-option').map((item) => item.text())).toEqual([
      '通过',
      '放过',
      '不通过',
      '通过',
      '放过',
      '不通过',
    ])
    expect(wrapper.text()).not.toContain('备注')
  })
})
