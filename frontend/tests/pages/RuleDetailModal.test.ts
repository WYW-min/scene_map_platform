import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import RuleDetailModal from '../../src/pages/standard-rules/RuleDetailModal.vue'
import type { StandardRuleDetail, StandardRuleItem } from '../../src/api/standardRules'

const stubs = {
  'a-modal': {
    props: ['open'],
    emits: ['update:open'],
    template: '<section v-if="open"><slot /></section>',
  },
  'a-tabs': {
    emits: ['change', 'tabClick'],
    template: `
      <div>
        <button class="tab-change-trigger" @click="$emit('change', 'versions')">切换</button>
        <button class="tab-click-trigger" @click="$emit('tabClick', 'versions')">点击当前</button>
        <slot />
      </div>
    `,
  },
  'a-tab-pane': { template: '<section><slot /></section>' },
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\')"><slot /></button>',
  },
  'a-tooltip': {
    props: ['title'],
    template: '<span :title="title"><slot /></span>',
  },
  'a-popover': {
    props: ['trigger', 'placement', 'overlayClassName', 'open'],
    emits: ['openChange'],
    template: `
      <span>
        <button class="popover-open-trigger" type="button" @click="$emit('openChange', true)">打开表达式</button>
        <slot />
        <span v-if="open" class="popover-content"><slot name="content" /></span>
      </span>
    `,
  },
  'a-table': {
    props: ['columns', 'dataSource', 'rowClassName'],
    template: `
      <table>
        <tbody>
          <tr
            v-for="record in dataSource"
            :key="record.id || record.sort_order"
            :class="rowClassName ? rowClassName(record) : ''"
          >
            <td v-for="column in columns" :key="column.key">
              <slot name="bodyCell" :column="column" :record="record">
                {{ column.dataIndex ? record[column.dataIndex] : '' }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    `,
  },
}

function makeItem(overrides: Partial<StandardRuleItem> = {}): StandardRuleItem {
  return {
    source_field_name: 'print_content',
    field_type: 'string',
    field_label: '打印内容',
    operator: '包含',
    compare_value: '物流',
    compare_value_end: '',
    weight: 50,
    logic_relation: 'and',
    logic_relation_label: '且',
    remark: '规则项备注不应展示',
    sort_order: 1,
    ...overrides,
  }
}

function makeDetail(): StandardRuleDetail {
  const items = [
    makeItem(),
    makeItem({
      source_field_name: 'sn',
      field_type: 'string',
      field_label: '售后单号',
      operator: '包含',
      compare_value: '2',
      weight: 30,
      logic_relation: 'or',
      logic_relation_label: '或',
      sort_order: 2,
    }),
    makeItem({
      source_field_name: 'is_quality_problem',
      field_type: 'boolean',
      field_label: '是否质量问题',
      operator: '等于',
      compare_value: 'true',
      weight: 20,
      logic_relation: '',
      logic_relation_label: '',
      sort_order: 3,
    }),
  ]
  return {
    id: 66,
    rule_code: 'PRJ-DEMO-001.RULE-20260521-0001',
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
    status: 'active',
    status_label: '生效中',
    current_version_id: 101,
    current_version_label: 'V1.1',
    version_count: 2,
    last_edited_by_id: 'mock-user-admin',
    last_edited_by: '管理员用户',
    last_edited_at: '2026-05-21T08:50:00',
    item_count: items.length,
    weight_total: 100,
    logic_expression: '(打印内容 包含 物流 且 售后单号 包含 2) 或 是否质量问题 等于 是',
    reference_text: '标准规则级备注',
    created_by_id: 'mock-user-admin',
    created_by: '管理员用户',
    created_at: '2026-05-20T09:02:00',
    updated_by_id: 'mock-user-admin',
    updated_by: '管理员用户',
    updated_at: '2026-05-21T08:50:00',
    published_at: null,
    offline_at: null,
    current_items: items,
    versions: [
      {
        id: 101,
        version_no: 2,
        version_label: 'V1.1',
        item_count: items.length,
        weight_total: 100,
        logic_expression: '打印内容 包含 物流 且 是否质量问题 等于 是',
        edited_by_id: 'mock-user-admin',
        edited_by: '管理员用户',
        edited_at: '2026-05-21T08:50:00',
        items,
      },
    ],
    operation_history: [
      {
        id: 1,
        operation_code: 'rule.update',
        operation_name: '编辑标准规则',
        operation_type: 'update',
        actor_id: 'mock-user-admin',
        actor_name: '管理员用户',
        created_at: '2026-05-21T08:50:00',
      },
      {
        id: 2,
        operation_code: 'rule.publish',
        operation_name: '发布标准规则',
        operation_type: 'publish',
        actor_id: 'mock-user-admin',
        actor_name: '管理员用户',
        created_at: '2026-05-21T09:50:00',
      },
    ],
  }
}

describe('RuleDetailModal', () => {
  it('renders compact rule identity, status badge, version count and structured expression', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      global: { stubs },
    })

    expect(wrapper.text()).toContain('规则编号')
    expect(wrapper.text()).toContain('PRJ-DEMO-001.RULE-20260521-0001')
    expect(wrapper.text()).not.toContain('所属项目')
    expect(wrapper.text()).not.toContain('客服语义场景地图（PRJ-DEMO-001）')
    expect(wrapper.text()).toContain('V1.1 · 共 2 版')
    expect(wrapper.text()).toContain('权重合计 100%')
    expect(wrapper.text()).toContain('50%')
    expect(wrapper.text()).toContain('标准规则级备注')
    expect(wrapper.text()).not.toContain('规则项备注不应展示')
    expect(wrapper.find('.rule-status-badge.active').exists()).toBe(true)
    expect(wrapper.find('.rule-expression-item').exists()).toBe(true)
    expect(wrapper.find('.rule-expression-paren').text()).toBe('(')
    expect(wrapper.findAll('.rule-expression-connector').map((item) => item.text())).toContain('且')
    expect(wrapper.findAll('.rule-expression-connector').map((item) => item.text())).toContain('或')
    await wrapper.find('.popover-open-trigger').trigger('click')
    expect(wrapper.find('.rule-expression-popover-content').text()).toContain(
      '(打印内容 包含 物流 且 售后单号 包含 2) 或 是否质量问题 等于 是',
    )
    expect(wrapper.text()).toContain('打印内容')
    expect(wrapper.text()).not.toContain('打印内容（print_content）')
    expect(wrapper.find('[title="打印内容（print_content）"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('编辑')
    expect(wrapper.text()).toContain('发布')
    expect(wrapper.text()).not.toContain('编辑标准规则')
    expect(wrapper.text()).not.toContain('发布标准规则')
  })

  it('renders reference text as a collapsible summary', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      global: { stubs },
    })

    expect(wrapper.find('.rule-detail-reference').exists()).toBe(true)
    expect(wrapper.find('.rule-detail-reference').classes()).not.toContain('expanded')
    expect(wrapper.find('.rule-detail-reference').text()).toContain('标准规则级备注')

    await wrapper.find('.rule-detail-reference-head button').trigger('click')

    expect(wrapper.find('.rule-detail-reference').classes()).toContain('expanded')
    expect(wrapper.find('.rule-detail-reference-head button').attributes('title')).toBe('收起备注')
  })

  it('balances expression rows with earlier rows receiving the extra item', () => {
    const detail = makeDetail()
    detail.current_items = Array.from({ length: 5 }, (_, index) =>
      makeItem({
        source_field_name: `field_${index + 1}`,
        field_label: `字段${index + 1}`,
        compare_value: String(index + 1),
        logic_relation: index < 4 ? 'and' : '',
        logic_relation_label: index < 4 ? '且' : '',
        sort_order: index + 1,
      }),
    )

    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail,
      },
      global: { stubs },
    })

    const rows = wrapper.find('[aria-label="完整规则项表达式"]').findAll('.rule-expression-row')
    expect(rows).toHaveLength(2)
    expect(rows[0].findAll('.rule-expression-item')).toHaveLength(3)
    expect(rows[1].findAll('.rule-expression-item')).toHaveLength(2)
  })

  it('emits edit from footer when edit permission is available', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
        canEdit: true,
      },
      global: { stubs },
    })

    const editButton = wrapper.findAll('button').find((button) => button.text() === '编辑')
    await editButton?.trigger('click')

    expect(wrapper.emitted('edit')).toHaveLength(1)
  })

  it('resets resized version expressions when changing tabs', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      attachTo: document.body,
      global: { stubs },
    })
    const resizeArea = wrapper.find<HTMLElement>('.rule-version-expression-resize').element
    resizeArea.style.height = '180px'

    await wrapper.find('.tab-change-trigger').trigger('click')

    expect(resizeArea.style.height).toBe('')
    wrapper.unmount()
  })

  it('resets resized version expressions when clicking the active tab again', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      attachTo: document.body,
      global: { stubs },
    })
    const resizeArea = wrapper.find<HTMLElement>('.rule-version-expression-resize').element
    resizeArea.style.height = '180px'

    await wrapper.find('.tab-click-trigger').trigger('click')

    expect(resizeArea.style.height).toBe('')
    wrapper.unmount()
  })

  it('pads operation history table with blank rows to keep pagination height stable', () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      global: { stubs },
    })

    expect(wrapper.findAll('.rule-history-placeholder-row')).toHaveLength(6)
  })

  it('does not open expression popover after resizing a version expression row', async () => {
    const wrapper = mount(RuleDetailModal, {
      props: {
        open: true,
        detail: makeDetail(),
      },
      attachTo: document.body,
      global: { stubs },
    })
    const resizeArea = wrapper.find('.rule-version-expression-resize')

    await resizeArea.trigger('pointerdown', { pointerId: 1, clientX: 180, clientY: 72 })
    await resizeArea.trigger('pointermove', { pointerId: 1, clientX: 180, clientY: 128 })
    await resizeArea.trigger('pointerup', { pointerId: 1, clientX: 180, clientY: 128 })
    await wrapper.find('.popover-open-trigger').trigger('click')

    expect(wrapper.find('.rule-expression-popover-content').exists()).toBe(false)
    wrapper.unmount()
  })
})
