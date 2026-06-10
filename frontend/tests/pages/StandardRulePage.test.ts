import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StandardRulePage from '../../src/pages/StandardRulePage.vue'
import * as projectApi from '../../src/api/projects'
import * as ruleApi from '../../src/api/standardRules'
import type { StandardRuleDetail, StandardRuleListItem } from '../../src/api/standardRules'
import { clearProjectContextForTest } from '../../src/session/projectContext'
import { setSessionSnapshotForTest } from '../../src/session/sessionState'

const confirmMock = vi.hoisted(() => vi.fn())
const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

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
  fetchStandardRuleFilterOptions: vi.fn(),
  fetchStandardRules: vi.fn(),
  fetchStandardRuleDetail: vi.fn(),
  publishStandardRule: vi.fn(),
  offlineStandardRule: vi.fn(),
  deleteStandardRule: vi.fn(),
}))

vi.mock('ant-design-vue', async (importOriginal) => {
  const actual = await importOriginal<typeof import('ant-design-vue')>()
  return {
    ...actual,
    message: messageMock,
    Modal: {
      confirm: confirmMock,
    },
  }
})

const sampleRule: StandardRuleListItem = {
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
  rule_name: '物流进度识别规则',
  rule_type: 'deterministic',
  rule_type_label: '确定性',
  status: 'unpublished',
  status_label: '未发布',
  current_version_id: 101,
  current_version_label: 'V1.0',
  version_count: 3,
  last_edited_by_id: 'mock-user-admin',
  last_edited_by: '管理员用户',
  last_edited_at: '2026-05-19T10:00:00',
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

const sampleRuleDetail: StandardRuleDetail = {
  ...sampleRule,
  current_items: [
    {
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
    },
  ],
  versions: [],
  operation_history: [],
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
  'a-pagination': { template: '<nav>pagination</nav>' },
  'a-tooltip': { template: '<span><slot /></span>' },
  PlusOutlined: { template: '<span />' },
  UploadOutlined: { template: '<span />' },
  ThunderboltOutlined: { template: '<span />' },
  RuleFormModal: {
    props: ['open'],
    template: '<section v-if="open">RuleFormModal open</section>',
  },
  RuleDetailModal: {
    props: ['open', 'canEdit'],
    emits: ['edit'],
    template: `
      <section v-if="open">
        RuleDetailModal open
        <button v-if="canEdit" type="button" @click="$emit('edit')">详情编辑</button>
      </section>
    `,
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
        area: '中国大陆',
      },
      {
        project_id: 1,
        level_1_id: 44,
        level_1_name: '无规则一级分类',
        level_2_id: 55,
        level_2_name: '无规则二级分类',
        level_3_id: 66,
        level_3_name: '无规则三级分类',
        area: '海外',
      },
    ])
    vi.mocked(ruleApi.fetchRuleFieldCandidates).mockResolvedValue([
      {
        source_field_name: 'print_content',
        field_type: 'string',
        default_label: '打印内容',
        field_kind: 'text',
        operators: ['包含', '不包含', '等于', '不等于', '为空', '不为空'],
      },
    ])
    vi.mocked(ruleApi.fetchStandardRuleFilterOptions).mockResolvedValue({
      rule_names: [sampleRule.rule_name],
      created_by: [sampleRule.created_by],
      statuses: [{ status: sampleRule.status, status_label: sampleRule.status_label }],
      category_paths: [
        {
          project_id: sampleRule.project_id,
          level_1_id: sampleRule.level_1_id,
          level_1_name: sampleRule.level_1_name,
          level_2_id: sampleRule.level_2_id,
          level_2_name: sampleRule.level_2_name,
          level_3_id: sampleRule.level_3_id,
          level_3_name: sampleRule.level_3_name,
          area: sampleRule.area,
        },
      ],
    })
    vi.mocked(ruleApi.fetchStandardRules).mockResolvedValue({
      items: [sampleRule],
      total: 1,
    })
    vi.mocked(ruleApi.fetchStandardRuleDetail).mockResolvedValue(sampleRuleDetail)
    vi.mocked(ruleApi.publishStandardRule).mockResolvedValue({
      code: 'OK',
      status: 'ok',
      msg: 'success',
      data: { status: 'active', status_label: '生效中' },
    })
    vi.mocked(ruleApi.offlineStandardRule).mockResolvedValue({
      code: 'OK',
      status: 'ok',
      msg: 'success',
      data: { status: 'offline', status_label: '已下线' },
    })
    vi.mocked(ruleApi.deleteStandardRule).mockResolvedValue({
      code: 'OK',
      status: 'ok',
      msg: 'success',
      data: { deleted: true, delete_mode: 'hard' },
    })
  })

  it('loads project options and renders standard rule rows', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })

    await flushPromises()

    expect(projectApi.fetchProjectOptions).toHaveBeenCalledOnce()
    expect(ruleApi.fetchRuleCategoryPaths).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchRuleFieldCandidates).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchStandardRuleFilterOptions).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchStandardRules).toHaveBeenCalledWith(
      expect.objectContaining({ projectId: 1, page: 1, pageSize: 10 }),
    )
    expect(ruleApi.fetchStandardRules).not.toHaveBeenCalledWith(
      expect.objectContaining({ pageSize: 500 }),
    )
    expect(wrapper.text()).toContain('规则列表')
    expect(wrapper.text()).toContain('物流进度识别规则')
    expect(wrapper.text()).toContain('V1.0')
    expect(wrapper.text()).toContain('共 3 版')
    expect(wrapper.text()).toContain('RULE-20260519-0001')
    expect(wrapper.text()).not.toContain('PRJ-DEMO-001.RULE-20260519-0001')
    expect(wrapper.text()).toContain('确定性')
    expect(wrapper.text()).toContain('中国大陆')
    expect(wrapper.text()).toContain('最近编辑')
    expect(wrapper.find('.rule-card-row').exists()).toBe(true)

    const cardLabels = wrapper.find('.rule-card-row').text()
    expect(cardLabels).toContain('一级分类')
    expect(cardLabels).toContain('二级分类')
    expect(cardLabels).toContain('三级分类')
    expect(cardLabels).toContain('创建信息')
    expect(cardLabels).toContain('当前状态')
    expect(cardLabels).toContain('2026-05-19 18:00')
    expect(cardLabels).toContain('最近编辑')
    expect(cardLabels).toContain('规则类型')
    expect(cardLabels).toContain('总权重 100%')
    expect(cardLabels).not.toContain('当前版本')
  })

  it('renders standard rule filters in prototype order with region and AI entry', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const filterText = wrapper.find('.rule-filter-band').text()
    const labels = ['规则名称', '创建人', '规则状态', '一级分类', '二级分类', '三级分类', '地域']
    labels.reduce((previousIndex, label) => {
      const nextIndex = filterText.indexOf(label)
      expect(nextIndex).toBeGreaterThan(previousIndex)
      return nextIndex
    }, -1)
    expect(filterText).toContain('物流进度识别规则')
    expect(filterText).toContain('中国大陆')
    expect(filterText).toContain('未发布')
    expect(filterText).not.toContain('生效中')
    expect(filterText).not.toContain('已下线')
    expect(filterText).not.toContain('无规则一级分类')
    expect(filterText).not.toContain('海外')
    expect(wrapper.find('.rule-list-toolbar').text()).toContain('AI 扩写')
  })

  it('opens create modal when quick create is clicked', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('RuleFormModal open')
  })

  it('opens import modal when batch import is clicked', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const importButton = wrapper.findAll('button').find((button) => button.text().includes('批量导入'))
    await importButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('RuleImportModal open')
  })

  it('checks category and field prerequisites before opening import modal', async () => {
    vi.mocked(ruleApi.fetchRuleCategoryPaths).mockResolvedValue([])
    const missingCategoryWrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const missingCategoryImportButton = missingCategoryWrapper
      .findAll('button')
      .find((button) => button.text().includes('批量导入'))
    await missingCategoryImportButton?.trigger('click')

    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '当前项目暂无已上线三级分类，请先维护场景信息',
      key: 'scene-map-feedback-standard-rule-import',
      duration: undefined,
    })
    expect(missingCategoryWrapper.text()).not.toContain('RuleImportModal open')

    messageMock.open.mockClear()
    vi.mocked(ruleApi.fetchRuleCategoryPaths).mockResolvedValue([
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
    ])
    vi.mocked(ruleApi.fetchRuleFieldCandidates).mockResolvedValue([])
    const missingFieldWrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const missingFieldImportButton = missingFieldWrapper
      .findAll('button')
      .find((button) => button.text().includes('批量导入'))
    await missingFieldImportButton?.trigger('click')

    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '当前项目暂无数据源字段，请先维护项目信息',
      key: 'scene-map-feedback-standard-rule-import',
      duration: undefined,
    })
    expect(missingFieldWrapper.text()).not.toContain('RuleImportModal open')
  })

  it('opens detail from rule card or detail action without preview entry', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    expect(wrapper.text()).not.toContain('预览')
    await wrapper.find('.rule-card-row').trigger('click')
    await flushPromises()

    expect(ruleApi.fetchStandardRuleDetail).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('RuleDetailModal open')

    vi.mocked(ruleApi.fetchStandardRuleDetail).mockClear()
    const actionWrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const detailButton = actionWrapper.findAll('button').find((button) => button.text().includes('详情'))
    await detailButton?.trigger('click')
    await flushPromises()

    expect(ruleApi.fetchStandardRuleDetail).toHaveBeenCalledWith(1)
    expect(actionWrapper.text()).toContain('RuleDetailModal open')
  })

  it('does not open detail when clicking edit action', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const editButton = wrapper.findAll('button').find((button) => button.text().includes('编辑'))
    await editButton?.trigger('click')
    await flushPromises()

    expect(ruleApi.fetchStandardRuleDetail).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('RuleFormModal open')
    expect(wrapper.text()).not.toContain('RuleDetailModal open')
  })

  it('opens edit modal from detail modal edit action', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    await wrapper.find('.rule-card-row').trigger('click')
    await flushPromises()

    const detailEditButton = wrapper.findAll('button').find((button) => button.text().includes('详情编辑'))
    await detailEditButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('RuleFormModal open')
    expect(wrapper.text()).not.toContain('RuleDetailModal open')
  })

  it('shows extra delete warning only for unpublished rules', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const deleteButton = wrapper.findAll('button').find((button) => button.text().includes('删除'))
    await deleteButton?.trigger('click')

    const unpublishedContent = confirmMock.mock.calls[0][0].content
    expect(JSON.stringify(unpublishedContent)).toContain('警告！未发布规则被删除将不可追溯！')

    confirmMock.mockClear()
    vi.mocked(ruleApi.fetchStandardRules).mockResolvedValue({
      items: [{ ...sampleRule, status: 'offline', status_label: '已下线' }],
      total: 1,
    })
    const offlineWrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const offlineDeleteButton = offlineWrapper.findAll('button').find((button) => button.text().includes('删除'))
    await offlineDeleteButton?.trigger('click')

    const offlineContent = confirmMock.mock.calls[0][0].content
    expect(JSON.stringify(offlineContent)).not.toContain('警告！未发布规则被删除将不可追溯！')
  })

  it('keeps delete action visible for active rules but blocks deletion with a message', async () => {
    vi.mocked(ruleApi.fetchStandardRules).mockResolvedValue({
      items: [{ ...sampleRule, status: 'active', status_label: '生效中' }],
      total: 1,
    })
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()

    const deleteButton = wrapper.findAll('button').find((button) => button.text().includes('删除'))
    expect(deleteButton?.exists()).toBe(true)
    await deleteButton?.trigger('click')

    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '生效中的标准规则不可删除，请先下线后再删除',
      key: 'standard-rule-active-delete-blocked',
      duration: undefined,
    })
    expect(confirmMock).not.toHaveBeenCalled()
  })

  it('patches the current row after publishing without reloading the list', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()
    const callsBeforePublish = vi.mocked(ruleApi.fetchStandardRules).mock.calls.length

    const publishButton = wrapper.findAll('button').find((button) => button.text().includes('发布'))
    await publishButton?.trigger('click')
    await confirmMock.mock.calls[0][0].onOk()
    await flushPromises()

    expect(ruleApi.publishStandardRule).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchStandardRules).toHaveBeenCalledTimes(callsBeforePublish)
    expect(wrapper.find('.rule-card-row').text()).toContain('生效中')
    expect(wrapper.find('.rule-card-row').text()).toContain('下线')
    expect(wrapper.find('.rule-card-row').text()).not.toContain('发布')
  })

  it('removes only the deleted row without reloading the list', async () => {
    const wrapper = mount(StandardRulePage, { global: { stubs } })
    await flushPromises()
    const callsBeforeDelete = vi.mocked(ruleApi.fetchStandardRules).mock.calls.length

    const deleteButton = wrapper.findAll('button').find((button) => button.text().includes('删除'))
    await deleteButton?.trigger('click')
    vi.mocked(ruleApi.fetchStandardRuleFilterOptions).mockResolvedValueOnce({
      rule_names: [],
      created_by: [],
      statuses: [],
      category_paths: [],
    })
    await confirmMock.mock.calls[0][0].onOk()
    await flushPromises()

    expect(ruleApi.deleteStandardRule).toHaveBeenCalledWith(1)
    expect(ruleApi.fetchStandardRules).toHaveBeenCalledTimes(callsBeforeDelete)
    expect(wrapper.text()).toContain('共 0 条标准规则')
    expect(wrapper.text()).toContain('暂无标准规则')
    expect(wrapper.text()).not.toContain('物流进度识别规则')
  })
})
