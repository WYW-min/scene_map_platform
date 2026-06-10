import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RuleFormModal from '../../src/pages/standard-rules/RuleFormModal.vue'
import * as standardRuleApi from '../../src/api/standardRules'
import type {
  RuleCategoryPath,
  RuleFieldCandidate,
  StandardRuleDetail,
  StandardRuleItem,
} from '../../src/api/standardRules'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

const categoryPaths: RuleCategoryPath[] = [
  {
    project_id: 1,
    level_1_id: 11,
    level_1_name: '交易服务',
    level_2_id: 22,
    level_2_name: '订单咨询',
    level_3_id: 33,
    level_3_name: '物流进度查询',
    area: '中国大陆',
  },
]

const fieldCandidates: RuleFieldCandidate[] = [
  {
    source_field_name: 'print_content',
    field_type: 'string',
    default_label: '打印内容',
    field_kind: 'text',
    operators: ['包含', '不包含', '等于', '不等于', '为空', '不为空'],
  },
  {
    source_field_name: 'sn',
    field_type: 'string',
    default_label: '序列号',
    field_kind: 'text',
    operators: ['包含', '不包含', '等于', '不等于', '为空', '不为空'],
  },
]

const stubs = {
  'a-modal': {
    props: ['open'],
    template: '<section v-if="open"><slot /></section>',
  },
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': {
    props: ['label'],
    template: '<label><span>{{ label }}</span><slot /></label>',
  },
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\')"><slot name="icon" /><slot /></button>',
  },
  'a-input': {
    props: ['value', 'placeholder', 'disabled'],
    emits: ['update:value', 'change'],
    template: `
      <input
        :disabled="disabled"
        :placeholder="placeholder"
        :value="value ?? ''"
        @input="$emit('update:value', $event.target.value); $emit('change', $event)"
      />
    `,
  },
  'a-textarea': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template: '<textarea :placeholder="placeholder" :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value)" />',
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
    template: '<select :disabled="disabled" :value="value ?? \'\'" :data-placeholder="placeholder" @change="handleChange"><option value="">{{ placeholder }}</option><slot /></select>',
  },
  'a-select-option': {
    props: ['value', 'label'],
    template: '<option :value="value"><slot>{{ label }}</slot></option>',
  },
  'a-range-picker': {
    template: '<div><slot name="separator" /></div>',
  },
  CheckCircleOutlined: { template: '<span />' },
  ClearOutlined: { template: '<span />' },
  DeleteOutlined: { template: '<span />' },
  PlusOutlined: { template: '<span />' },
}

function makeItem(overrides: Partial<StandardRuleItem> = {}): StandardRuleItem {
  return {
    source_field_name: 'print_content',
    field_type: 'string',
    field_label: '打印内容',
    operator: '包含',
    compare_value: '物流',
    compare_value_end: '',
    weight: 100,
    logic_relation: '',
    logic_relation_label: '',
    remark: '',
    sort_order: 1,
    ...overrides,
  }
}

function makeDetail(items: StandardRuleItem[]): StandardRuleDetail {
  return {
    id: 1,
    rule_code: 'PRJ-DEMO-001.RULE-20260519-0001',
    project_id: 1,
    project_code: 'PRJ-DEMO-001',
    project_name: '客服语义场景地图',
    level_1_id: 11,
    level_1_name: '交易服务',
    level_2_id: 22,
    level_2_name: '订单咨询',
    level_3_id: 33,
    level_3_name: '物流进度查询',
    area: '中国大陆',
    rule_name: '物流规则',
    rule_type: 'deterministic',
    rule_type_label: '确定性',
    status: 'unpublished',
    status_label: '未发布',
    current_version_id: 101,
    current_version_label: 'V1.0',
    last_edited_by_id: 'mock-user-admin',
    last_edited_by: '管理员用户',
    last_edited_at: '2026-05-19T10:00:00',
    item_count: items.length,
    weight_total: items.reduce((sum, item) => sum + item.weight, 0),
    logic_expression: '打印内容 包含 物流',
    reference_text: '',
    created_by_id: 'mock-user-admin',
    created_by: '管理员用户',
    created_at: '2026-05-19T10:00:00',
    updated_by_id: 'mock-user-admin',
    updated_by: '管理员用户',
    updated_at: '2026-05-19T10:00:00',
    published_at: null,
    offline_at: null,
    current_items: items,
    versions: [],
    operation_history: [],
  }
}

async function mountOpenModal(detail: StandardRuleDetail) {
  const wrapper = mount(RuleFormModal, {
    props: {
      open: false,
      mode: 'edit',
      projectId: 1,
      categoryPaths,
      fieldCandidates,
      detail,
    },
    global: { stubs },
  })
  await wrapper.setProps({ open: true })
  await flushPromises()
  return wrapper
}

async function mountOpenCreateModal() {
  const wrapper = mount(RuleFormModal, {
    props: {
      open: false,
      mode: 'create',
      projectId: 1,
      categoryPaths,
      fieldCandidates,
      detail: null,
    },
    global: { stubs },
  })
  await wrapper.setProps({ open: true })
  await flushPromises()
  return wrapper
}

async function mountOpenModalWithCategoryPaths(
  detail: StandardRuleDetail,
  paths: RuleCategoryPath[],
) {
  const wrapper = mount(RuleFormModal, {
    props: {
      open: false,
      mode: 'edit',
      projectId: 1,
      categoryPaths: paths,
      fieldCandidates,
      detail,
    },
    global: { stubs },
  })
  await wrapper.setProps({ open: true })
  await flushPromises()
  return wrapper
}

function validateButton(wrapper: ReturnType<typeof mount>) {
  const button = wrapper.findAll('button').find((item) => item.text().trim() === '校验')
  expect(button).toBeTruthy()
  return button!
}

describe('RuleFormModal rule item validation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows local summary and row error without global message toast', async () => {
    const wrapper = await mountOpenModal(
      makeDetail([
        makeItem({ sort_order: 1, weight: 80, logic_relation: 'and', logic_relation_label: '且' }),
        makeItem({
          source_field_name: 'sn',
          field_label: '序列号',
          compare_value: '',
          sort_order: 2,
          weight: 10,
        }),
      ]),
    )

    await validateButton(wrapper).trigger('click')
    await flushPromises()

    expect(messageMock.success).not.toHaveBeenCalled()
    expect(messageMock.warning).not.toHaveBeenCalled()
    expect(messageMock.open).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('校验未通过：1/2 条通过，1 条异常')
    expect(wrapper.text()).toContain('比较值不能为空')
    expect(wrapper.text()).not.toContain('第 2 条规则项：比较值不能为空')
    expect(wrapper.findAll('.rule-item-group-valid')).toHaveLength(1)
    expect(wrapper.findAll('.rule-item-group-invalid')).toHaveLength(1)
  })

  it('keeps current historical category visible when it is not in online candidates', async () => {
    const wrapper = await mountOpenModalWithCategoryPaths(makeDetail([makeItem()]), [])

    expect(wrapper.text()).toContain('交易服务')
    expect(wrapper.text()).toContain('订单咨询')
    expect(wrapper.text()).toContain('物流进度查询')
  })

  it('marks all rule items as valid after successful validation', async () => {
    const wrapper = await mountOpenModal(makeDetail([makeItem()]))

    await validateButton(wrapper).trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('校验通过：1/1 条')
    expect(wrapper.findAll('.rule-item-group-valid')).toHaveLength(1)
    expect(wrapper.findAll('.rule-item-group-invalid')).toHaveLength(0)
    expect(wrapper.find('.rule-item-error').exists()).toBe(false)
  })

  it('resets validation summary to pending after editing a rule item', async () => {
    const wrapper = await mountOpenModal(makeDetail([makeItem()]))
    await validateButton(wrapper).trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('校验通过：1/1 条')

    const compareInput = wrapper.find('input[placeholder="请输入比较值"]')
    expect(compareInput.exists()).toBe(true)
    await compareInput.setValue('订单')
    await flushPromises()

    expect(wrapper.text()).toContain('待校验：共 1 条')
    expect(wrapper.findAll('.rule-item-group-valid')).toHaveLength(0)
    expect(wrapper.findAll('.rule-item-group-invalid')).toHaveLength(0)
  })

  it('uses the same empty-value hint as sample conditions for text rule items', async () => {
    const wrapper = await mountOpenModal(makeDetail([makeItem({ operator: '为空', compare_value: '' })]))

    expect(wrapper.find('input[placeholder="匹配 NULL 或空字符串，无需填写比较值"]').exists()).toBe(true)
  })

  it('dedupes rapid invalid submit warnings', async () => {
    const wrapper = await mountOpenCreateModal()
    const submitButton = wrapper.findAll('button').find((item) => item.text().includes('保存并发布'))
    expect(submitButton).toBeTruthy()

    for (let index = 0; index < 5; index += 1) {
      await submitButton!.trigger('click')
    }

    expect(messageMock.open).toHaveBeenCalledTimes(1)
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '请修正红字提示项',
      key: 'scene-map-feedback-rule-form-submit',
      duration: undefined,
    })
    expect(wrapper.text()).toContain('请选择一级分类')
  })

  it('does not call update API when edit payload is unchanged', async () => {
    const updateSpy = vi.spyOn(standardRuleApi, 'updateStandardRule')
    const wrapper = await mountOpenModal(makeDetail([makeItem()]))

    const submitButton = wrapper.findAll('button').find((item) => item.text().trim() === '确认')
    expect(submitButton).toBeTruthy()
    await submitButton!.trigger('click')
    await flushPromises()

    expect(updateSpy).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'info',
      content: '未检测到变更',
      key: 'scene-map-feedback-rule-form-submit',
      duration: undefined,
    })
  })
})
