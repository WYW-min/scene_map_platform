import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import BatchCreateModal from '../../src/pages/annotation/BatchCreateModal.vue'

const apiMock = vi.hoisted(() => ({
  countAnnotationSamples: vi.fn(),
  createAnnotationBatch: vi.fn(),
}))

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('../../src/api/annotation', () => apiMock)
vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

const fields = [
  {
    source_field_name: 'new_predict_industry_name1',
    field_type: 'string',
    label: '预测行业',
    title: '预测行业（new_predict_industry_name1，string）',
  },
  {
    source_field_name: 'print_count',
    field_type: 'decimal',
    label: '打印张数',
    title: '打印张数（print_count，decimal）',
  },
]

const stubs = {
  'a-modal': {
    props: ['open'],
    emits: ['cancel'],
    template: '<section v-if="open"><slot /></section>',
  },
  'a-button': {
    props: ['loading', 'icon'],
    emits: ['click'],
    template: '<button type="button" :disabled="loading" @click="$emit(\'click\')"><slot /></button>',
  },
  'a-input': {
    props: ['value', 'placeholder', 'disabled'],
    emits: ['update:value', 'change', 'input'],
    template: `
      <input
        :disabled="disabled"
        :placeholder="placeholder"
        :value="value ?? ''"
        @input="$emit('update:value', $event.target.value); $emit('input', $event); $emit('change', $event)"
      />
    `,
  },
  'a-input-number': {
    props: ['value', 'placeholder', 'disabled'],
    emits: ['update:value', 'change'],
    template: `
      <input
        type="number"
        :disabled="disabled"
        :placeholder="placeholder"
        :value="value ?? ''"
        @input="$emit('update:value', Number($event.target.value)); $emit('change', Number($event.target.value))"
      />
    `,
  },
  'a-textarea': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template: '<textarea :placeholder="placeholder" :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value)" />',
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
    props: ['value', 'label'],
    template: '<option :value="value"><slot>{{ label }}</slot></option>',
  },
  'a-range-picker': {
    template: '<div><slot name="separator" /></div>',
  },
  CalculatorOutlined: { template: '<span />' },
  ClearOutlined: { template: '<span />' },
  DeleteOutlined: { template: '<span />' },
  PlusOutlined: { template: '<span />' },
  SaveOutlined: { template: '<span />' },
}

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => {
    resolve = done
  })
  return { promise, resolve }
}

async function fillRequiredForm(wrapper: ReturnType<typeof mount>) {
  await wrapper.find('input[placeholder="请输入批次名称"]').setValue('空值样本')
  await wrapper.find('input[placeholder="请输入抽取条数"]').setValue('100')
  await wrapper.findAll('button').find((item) => item.text().includes('增加'))!.trigger('click')
  await flushPromises()
  await wrapper.findAll('select')[0].setValue('new_predict_industry_name1')
  await flushPromises()
  await wrapper.findAll('select')[1].setValue('为空')
  await flushPromises()
}

describe('BatchCreateModal', () => {
  afterEach(() => {
    vi.clearAllMocks()
  })

  it('keeps calculated sample count visible while submit is pending', async () => {
    apiMock.countAnnotationSamples.mockResolvedValue({
      code: 'OK',
      data: { count: 100 },
    })
    const createDeferred = deferred({
      code: 'OK',
      data: { id: 1 },
    })
    apiMock.createAnnotationBatch.mockReturnValue(createDeferred.promise)
    const wrapper = mount(BatchCreateModal, {
      props: {
        open: true,
        projectId: 1,
        fields,
      },
      global: { stubs },
    })

    await fillRequiredForm(wrapper)
    await wrapper.findAll('button').find((item) => item.text().includes('计算'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('计算正确：预计抽取 100 条样本')

    await wrapper.findAll('button').find((item) => item.text().includes('保存'))!.trigger('click')
    await flushPromises()

    expect(apiMock.createAnnotationBatch).toHaveBeenCalledOnce()
    expect(wrapper.text()).toContain('计算正确：预计抽取 100 条样本')

    createDeferred.resolve({
      code: 'OK',
      data: { id: 1 },
    })
    await flushPromises()
  })

  it('labels pending condition count as filters instead of samples', async () => {
    const wrapper = mount(BatchCreateModal, {
      props: {
        open: true,
        projectId: 1,
        fields,
      },
      global: { stubs },
    })

    expect(wrapper.text()).toContain('待计算：无筛选条件，全量抽样')

    await wrapper.findAll('button').find((item) => item.text().includes('增加'))!.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('待计算：1 条筛选条件，样本数未统计')
  })

  it('renders base field errors inside the form before submit', async () => {
    const wrapper = mount(BatchCreateModal, {
      props: {
        open: true,
        projectId: 1,
        fields,
      },
      global: { stubs },
    })

    await wrapper.findAll('button').find((item) => item.text().includes('保存'))!.trigger('click')
    await flushPromises()

    expect(apiMock.createAnnotationBatch).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '请修正红字提示项',
      key: 'scene-map-feedback-annotation-create',
      duration: undefined,
    })
    expect(wrapper.text()).toContain('请填写批次名称')
    expect(wrapper.text()).toContain('请填写有效的抽取条数')
  })

  it('shows precise condition validation error before requesting sample count', async () => {
    const wrapper = mount(BatchCreateModal, {
      props: {
        open: true,
        projectId: 1,
        fields,
      },
      global: { stubs },
    })

    await wrapper.find('input[placeholder="请输入批次名称"]').setValue('非法区间样本')
    await wrapper.find('input[placeholder="请输入抽取条数"]').setValue('100')
    await wrapper.findAll('button').find((item) => item.text().includes('增加'))!.trigger('click')
    await flushPromises()
    await wrapper.findAll('select')[0].setValue('print_count')
    await flushPromises()
    await wrapper.findAll('select')[1].setValue('介于')
    await flushPromises()
    const numberInputs = wrapper.findAll('input[type="number"]')
    await numberInputs[1].setValue('10')
    await numberInputs[2].setValue('1')

    await wrapper.findAll('button').find((item) => item.text().includes('计算'))!.trigger('click')
    await flushPromises()

    expect(apiMock.countAnnotationSamples).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('数值区间下限不能大于上限')
  })
})
