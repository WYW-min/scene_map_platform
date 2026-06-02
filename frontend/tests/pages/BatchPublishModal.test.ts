import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import BatchPublishModal from '../../src/pages/annotation/BatchPublishModal.vue'

const apiMock = vi.hoisted(() => ({
  previewAnnotationBatchAssignment: vi.fn(),
  publishAnnotationBatch: vi.fn(),
}))

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('../../src/api/annotation', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../src/api/annotation')>()),
  previewAnnotationBatchAssignment: apiMock.previewAnnotationBatchAssignment,
  publishAnnotationBatch: apiMock.publishAnnotationBatch,
}))
vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

const batch = {
  id: 8,
  batch_code: 'PRJ.BATCH-20260527-0001',
  batch_name: '测试批次',
  project_id: 1,
  project_code: 'PRJ-20260527-0001',
  project_name: '项目',
  description: '',
  status: 'unpublished',
  status_label: '未发布',
  task_total: 6,
  annotated_count: 0,
  progress: 0,
  my_task_total: 6,
  my_annotated_count: 0,
  my_progress: 0,
  annotator_count: 1,
  sample_condition_count: 0,
  sample_conditions: [],
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-27T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-27T10:00:00',
}

const fields = [
  {
    source_field_name: 'print_count',
    field_type: 'decimal',
    label: '打印张数',
    title: '打印张数（print_count，decimal）',
  },
]

const users = [
  { user_id: 'mock-user-admin', display_name: '管理员用户' },
  { user_id: 'mock-user-operator', display_name: '运营人员用户' },
]

const stubs = {
  'a-modal': {
    props: ['open'],
    emits: ['cancel'],
    template: '<section v-if="open"><slot /></section>',
  },
  'a-button': {
    props: ['loading', 'disabled', 'icon'],
    emits: ['click'],
    template: '<button type="button" :disabled="loading || disabled" @click="$emit(\'click\')"><slot /></button>',
  },
  'a-input': {
    props: ['value', 'placeholder', 'disabled'],
    emits: ['update:value', 'change', 'input'],
    template: '<input :disabled="disabled" :placeholder="placeholder" :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value); $emit(\'input\', $event); $emit(\'change\', $event)" />',
  },
  'a-input-number': {
    props: ['value', 'placeholder', 'disabled'],
    emits: ['update:value', 'change'],
    template: '<input type="number" :disabled="disabled" :placeholder="placeholder" :value="value ?? \'\'" @input="$emit(\'update:value\', Number($event.target.value)); $emit(\'change\', Number($event.target.value))" />',
  },
  'a-select': {
    props: ['value', 'disabled', 'placeholder'],
    emits: ['update:value', 'change'],
    methods: {
      handleChange(event: Event) {
        const value = (event.target as HTMLSelectElement).value || undefined
        this.$emit('update:value', value)
        this.$emit('change', value)
      },
    },
    template: '<select :disabled="disabled" :value="value ?? \'\'" @change="handleChange"><option value="">{{ placeholder }}</option><slot /></select>',
  },
  'a-select-option': {
    props: ['value', 'label', 'disabled'],
    template: '<option :value="value" :disabled="disabled"><slot>{{ label }}</slot></option>',
  },
  'a-range-picker': {
    template: '<div><slot name="separator" /></div>',
  },
  CalculatorOutlined: { template: '<span />' },
  ClearOutlined: { template: '<span />' },
  DeleteOutlined: { template: '<span />' },
  PlusOutlined: { template: '<span />' },
  RightOutlined: { template: '<span />' },
  SendOutlined: { template: '<span />' },
}

describe('BatchPublishModal', () => {
  afterEach(() => {
    vi.clearAllMocks()
  })

  it('calculates ordered assignment plans before publishing', async () => {
    apiMock.previewAnnotationBatchAssignment.mockResolvedValue({
      code: 'OK',
      data: {
        batch_id: 8,
        task_total: 6,
        assigned_count: 6,
        remaining_count: 0,
        items: [
          {
            assignment_index: 1,
            target_user_id: 'mock-user-admin',
            target_user_name: '管理员用户',
            expected_count: 6,
            matched_count: 6,
            assigned_count: 4,
            remaining_count: 2,
            insufficient: false,
          },
          {
            assignment_index: 2,
            target_user_id: 'mock-user-operator',
            target_user_name: '运营人员用户',
            expected_count: 6,
            matched_count: 2,
            assigned_count: 2,
            remaining_count: 0,
            insufficient: true,
          },
        ],
      },
    })
    apiMock.publishAnnotationBatch.mockResolvedValue({
      code: 'OK',
      data: { status: 'in_progress', status_label: '进行中', assigned_count: 6, remaining_count: 0 },
    })
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.findAll('button').find((item) => item.text().includes('增加分配项'))!.trigger('click')
    await wrapper.findAll('button').filter((item) => item.text().includes('计算'))[1].trigger('click')
    await flushPromises()

    expect(apiMock.previewAnnotationBatchAssignment).toHaveBeenCalledWith(8, {
      assignments: [
        expect.objectContaining({ target_user_id: 'mock-user-admin', assign_count: 6, conditions: [] }),
        expect.objectContaining({ target_user_id: 'mock-user-operator', assign_count: 6, conditions: [] }),
      ],
    })
    expect(wrapper.text()).toContain('已计算 2/2 项')

    await wrapper.findAll('button').find((item) => item.text().includes('确认发布'))!.trigger('click')
    await flushPromises()

    expect(apiMock.publishAnnotationBatch).toHaveBeenCalledWith(8, {
      assignments: [
        expect.objectContaining({ assign_count: 6 }),
        expect.objectContaining({ assign_count: 6 }),
      ],
    })
    expect(wrapper.emitted('published')).toEqual([[batch.id]])
  })

  it('calculates all assignments from the footer action', async () => {
    apiMock.previewAnnotationBatchAssignment.mockResolvedValue({
      code: 'OK',
      data: {
        batch_id: 8,
        task_total: 6,
        assigned_count: 6,
        remaining_count: 0,
        items: [
          {
            assignment_index: 1,
            target_user_id: 'mock-user-admin',
            target_user_name: '管理员用户',
            expected_count: 6,
            matched_count: 6,
            assigned_count: 4,
            remaining_count: 2,
            insufficient: false,
          },
          {
            assignment_index: 2,
            target_user_id: 'mock-user-operator',
            target_user_name: '运营人员用户',
            expected_count: 6,
            matched_count: 2,
            assigned_count: 2,
            remaining_count: 0,
            insufficient: true,
          },
        ],
      },
    })
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.findAll('button').find((item) => item.text().includes('增加分配项'))!.trigger('click')
    await wrapper.findAll('button').find((item) => item.text().includes('计算全部'))!.trigger('click')
    await flushPromises()

    expect(apiMock.previewAnnotationBatchAssignment).toHaveBeenCalledTimes(2)
    expect(apiMock.previewAnnotationBatchAssignment).toHaveBeenLastCalledWith(8, {
      assignments: [
        expect.objectContaining({ target_user_id: 'mock-user-admin' }),
        expect.objectContaining({ target_user_id: 'mock-user-operator' }),
      ],
    })
    expect(wrapper.text()).toContain('已计算 2/2 项')
  })

  it('shows remaining tasks as default creator assignment', async () => {
    apiMock.previewAnnotationBatchAssignment.mockResolvedValue({
      code: 'OK',
      data: {
        batch_id: 8,
        task_total: 6,
        assigned_count: 4,
        remaining_count: 2,
        default_assigned_count: 2,
        default_assignee_id: 'mock-user-admin',
        default_assignee_name: '管理员用户',
        items: [
          {
            assignment_index: 1,
            target_user_id: 'mock-user-admin',
            target_user_name: '管理员用户',
            expected_count: 4,
            matched_count: 6,
            assigned_count: 4,
            remaining_count: 2,
            insufficient: false,
          },
        ],
      },
    })
    apiMock.publishAnnotationBatch.mockResolvedValue({
      code: 'OK',
      data: {
        status: 'in_progress',
        status_label: '进行中',
        assigned_count: 6,
        explicit_assigned_count: 4,
        default_assigned_count: 2,
        default_assignee_id: 'mock-user-admin',
        default_assignee_name: '管理员用户',
        remaining_count: 0,
      },
    })
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.find('.annotation-publish-count-field input').setValue('4')
    await wrapper.findAll('button').find((item) => item.text().includes('计算'))!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('默认归创建者 2 条')

    await wrapper.findAll('button').find((item) => item.text().includes('确认发布'))!.trigger('click')
    await flushPromises()

    expect(messageMock.open).toHaveBeenCalledWith(
      expect.objectContaining({
        content: '批次已发布，实际分配 6 条，默认归创建者 2 条',
        type: 'success',
      }),
    )
  })

  it('clears assignment fields without changing condition expanded state', async () => {
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.find('.annotation-publish-condition-head').trigger('click')
    await flushPromises()
    expect(wrapper.find('.annotation-publish-condition-body').exists()).toBe(true)

    await wrapper.find('button[title="清空分配项"]').trigger('click')
    await flushPromises()

    expect((wrapper.find('.annotation-publish-assignee-field select').element as HTMLSelectElement).value).toBe('')
    expect((wrapper.find('.annotation-publish-count-field input').element as HTMLInputElement).value).toBe('')
    expect(wrapper.text()).toContain('未设置')
    expect(wrapper.find('.annotation-publish-condition-body').exists()).toBe(true)
  })

  it('rejects duplicate assignees before requesting assignment preview', async () => {
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.findAll('button').find((item) => item.text().includes('增加分配项'))!.trigger('click')
    await flushPromises()
    await wrapper.findAll('.annotation-publish-assignee-field select')[1].setValue('mock-user-admin')
    await flushPromises()
    await wrapper.findAll('button').filter((item) => item.text().includes('计算'))[1].trigger('click')
    await flushPromises()

    expect(apiMock.previewAnnotationBatchAssignment).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('被分配人已重复，请选择其他人员')
  })

  it('marks later calculated assignments stale after changing a previous assignment', async () => {
    apiMock.previewAnnotationBatchAssignment.mockResolvedValue({
      code: 'OK',
      data: {
        batch_id: 8,
        task_total: 6,
        assigned_count: 6,
        remaining_count: 0,
        items: [
          {
            assignment_index: 1,
            target_user_id: 'mock-user-admin',
            target_user_name: '管理员用户',
            expected_count: 6,
            matched_count: 6,
            assigned_count: 4,
            remaining_count: 2,
            insufficient: false,
          },
          {
            assignment_index: 2,
            target_user_id: 'mock-user-operator',
            target_user_name: '运营人员用户',
            expected_count: 6,
            matched_count: 2,
            assigned_count: 2,
            remaining_count: 0,
            insufficient: true,
          },
        ],
      },
    })
    const wrapper = mount(BatchPublishModal, {
      props: {
        open: true,
        batch,
        fields,
        users,
        currentUser: users[0],
      },
      global: { stubs },
    })

    await wrapper.findAll('button').find((item) => item.text().includes('增加分配项'))!.trigger('click')
    await wrapper.findAll('button').find((item) => item.text().includes('计算全部'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('已计算 2/2 项')

    await wrapper.find('.annotation-publish-count-field input').setValue('3')
    await flushPromises()

    expect(wrapper.text()).toContain('需重新计算')
  })
})
