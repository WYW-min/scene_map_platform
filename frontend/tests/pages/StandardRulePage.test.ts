import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StandardRulePage from '../../src/pages/StandardRulePage.vue'
import * as projectApi from '../../src/api/projects'
import * as ruleApi from '../../src/api/standardRules'
import type { StandardRuleListItem } from '../../src/api/standardRules'
import { clearProjectContextForTest } from '../../src/session/projectContext'
import { setSessionSnapshotForTest } from '../../src/session/sessionState'

vi.mock('../../src/api/projects', () => ({
  fetchProjectOptions: vi.fn(),
}))

vi.mock('../../src/api/standardRules', () => ({
  ruleStatusOptions: [
    { value: 'unpublished', label: '未发布' },
    { value: 'active', label: '生效中' },
    { value: 'offline', label: '已下线' },
  ],
  fetchRuleCategoryPaths: vi.fn(),
  fetchRuleFieldCandidates: vi.fn(),
  fetchStandardRules: vi.fn(),
  fetchStandardRuleDetail: vi.fn(),
  publishStandardRule: vi.fn(),
  offlineStandardRule: vi.fn(),
  deleteStandardRule: vi.fn(),
}))

const sampleRule: StandardRuleListItem = {
  id: 1,
  project_id: 1,
  project_code: 'PRJ-DEMO-001',
  project_name: '客服语义场景地图',
  level_1_id: 11,
  level_1_name: '交易服务',
  level_2_id: 22,
  level_2_name: '订单咨询',
  level_3_id: 33,
  level_3_name: '物流进度查询',
  rule_name: '物流进度识别规则',
  rule_type: 'deterministic',
  rule_type_label: '确定性',
  status: 'unpublished',
  status_label: '未发布',
  current_version_id: 101,
  current_version_label: 'V1.0',
  item_count: 1,
  weight_total: 100,
  logic_expression: '打印内容 包含 物流',
  reference_text: '用于识别物流进度咨询',
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-19T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-19T10:00:00',
  published_at: null,
  offline_at: null,
}

const stubs = {
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\')"><slot name="icon" /><slot /></button>',
  },
  'a-input': { props: ['value'], template: '<input :value="value" />' },
  'a-select': { template: '<select><slot /></select>' },
  'a-select-option': { template: '<option><slot /></option>' },
  'a-space': { template: '<div><slot /></div>' },
  'a-table': {
    props: ['columns', 'dataSource'],
    template: `
      <table>
        <tbody>
          <tr v-for="(record, index) in dataSource" :key="record.id">
            <td v-for="column in columns" :key="column.key">
              <slot name="bodyCell" :column="column" :record="record" :index="index">
                {{ column.dataIndex ? record[column.dataIndex] : '' }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    `,
  },
  'a-tooltip': { template: '<span><slot /></span>' },
  PlusOutlined: { template: '<span />' },
  UploadOutlined: { template: '<span />' },
  RuleFormModal: {
    props: ['open'],
    template: '<section v-if="open">RuleFormModal open</section>',
  },
  RuleDetailModal: {
    props: ['open'],
    template: '<section v-if="open">RuleDetailModal open</section>',
  },
  RuleImportModal: {
    props: ['open'],
    template: '<section v-if="open">RuleImportModal open</section>',
  },
}

describe('StandardRulePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    clearProjectContextForTest()
    setSessionSnapshotForTest({
      authenticated: true,
      session: {
        user: { display_name: '管理员用户' },
        roles: [{ code: 'admin', name: '管理员' }],
        menus: [{ code: 'menu.standard_library' }],
        buttons: [
          { code: 'button.standard_library.create' },
          { code: 'button.standard_library.import' },
          { code: 'button.standard_library.edit' },
          { code: 'button.standard_library.status' },
          { code: 'button.standard_library.delete' },
        ],
        apis: [],
      },
    })
    vi.mocked(projectApi.fetchProjectOptions).mockResolvedValue([
      {
        id: 1,
        name: '客服语义场景地图',
        project_code: 'PRJ-DEMO-001',
        owner_name: '王运营',
        status: 'enabled',
      },
    ])
    vi.mocked(ruleApi.fetchRuleCategoryPaths).mockResolvedValue([
      {
        project_id: 1,
        level_1_id: 11,
        level_1_name: '交易服务',
        level_2_id: 22,
        level_2_name: '订单咨询',
        level_3_id: 33,
        level_3_name: '物流进度查询',
      },
    ])
    vi.mocked(ruleApi.fetchRuleFieldCandidates).mockResolvedValue([
      {
        source_field_name: 'print_content',
        field_type: 'string',
        default_label: '打印内容',
        field_kind: 'text',
        operators: ['包含', '不包含', '为空', '等于', '不等于'],
      },
    ])
    vi.mocked(ruleApi.fetchStandardRules).mockResolvedValue({
      items: [sampleRule],
      total: 1,
    })
  })

  it('loads project options and renders standard rule rows', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })

    await flushPromises()

    expect(projectApi.fetchProjectOptions).toHaveBeenCalledOnce()
    expect(ruleApi.fetchRuleCategoryPaths).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchRuleFieldCandidates).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('标准规则列表')
    expect(wrapper.text()).toContain('物流进度识别规则')
  })

  it('opens create modal when quick create is clicked', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('RuleFormModal open')
  })
})
