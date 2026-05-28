import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import BatchTaskDrawer from '../../src/pages/annotation/BatchTaskDrawer.vue'
import type { AnnotationTaskList } from '../../src/api/annotation'

const taskList: AnnotationTaskList = {
  total: 1,
  display_fields: [
    {
      id: 1,
      source_field_name: 'print_content',
      field_type: 'string',
      display_alias: '打印内容',
      sort_order: 1,
    },
    {
      id: 2,
      source_field_name: 'print_count',
      field_type: 'int',
      display_alias: '打印张数',
      sort_order: 2,
    },
  ],
  items: [
    {
      id: 10,
      task_code: 'PRJ-20260522-0055.BATCH-20260527-0001.TASK-20260527-0001',
      row_index: 1,
      current_handler_id: 'mock-user-admin',
      current_handler: '管理员用户',
      status: 'unannotated',
      status_label: '未标注',
      task_version: 1,
      sample_snapshot: { print_content: '物流咨询', print_count: 3 },
      prediction_result: '物流进度查询',
      prediction_method: '模型',
    },
  ],
}

const stubs = {
  'a-drawer': { template: '<section><slot /></section>' },
  'a-space': { template: '<span><slot /></span>' },
  'a-button': { template: '<button><slot /></button>' },
  'a-tooltip': { template: '<span><slot /></span>' },
  'a-table': { template: '<table><slot /></table>' },
  'a-table-column': {
    props: ['title', 'dataIndex', 'width', 'fixed'],
    template: '<div><span class="column-title">{{ title }}</span><slot :record="{ task_code: \'PRJ-20260522-0055.BATCH-20260527-0001.TASK-20260527-0001\', status: \'unannotated\', status_label: \'未标注\', sample_snapshot: {} }" /></div>',
  },
  'a-pagination': { template: '<nav>pagination</nav>' },
}

describe('BatchTaskDrawer', () => {
  it('renders fixed task columns before business fields', () => {
    const wrapper = mount(BatchTaskDrawer, {
      props: {
        open: true,
        batch: null,
        taskList,
        loading: false,
        page: 1,
        pageSize: 20,
        selectedRowKeys: [],
        canAnnotate: true,
        canTransfer: true,
      },
      global: { stubs },
    })

    const headers = wrapper.findAll('.column-title').map((item) => item.text())
    expect(headers.slice(0, 5)).toEqual(['任务编号', '任务状态', '当前处理人', '打印内容', '打印张数'])
    expect(headers.at(-1)).toBe('操作')
  })
})
