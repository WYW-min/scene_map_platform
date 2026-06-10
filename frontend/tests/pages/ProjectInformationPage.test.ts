import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ProjectInformationPage from '../../src/pages/ProjectInformationPage.vue'
import * as projectApi from '../../src/api/projects'
import type { ProjectDetail, ProjectListItem } from '../../src/api/projects'
import { setSessionSnapshotForTest } from '../../src/session/sessionState'

vi.mock('../../src/api/projects', () => ({
  createProject: vi.fn(),
  deleteProject: vi.fn(),
  disableProject: vi.fn(),
  enableProject: vi.fn(),
  fetchDataSourceFields: vi.fn(),
  fetchDataSources: vi.fn(),
  fetchProjectDetail: vi.fn(),
  fetchProjectDataSourceFields: vi.fn(),
  fetchProjectOwners: vi.fn(),
  fetchProjectOptions: vi.fn(),
  fetchProjects: vi.fn(),
  updateProject: vi.fn(),
}))

vi.mock('ant-design-vue', async (importOriginal) => {
  const actual = await importOriginal<typeof import('ant-design-vue')>()
  return {
    ...actual,
    message: {
      success: vi.fn(),
      error: vi.fn(),
      warning: vi.fn(),
      info: vi.fn(),
    },
    Modal: {
      confirm: vi.fn((options) => options.onOk?.()),
    },
  }
})

const sampleProject: ProjectListItem = {
  id: 1,
  project_code: 'PRJ-20260513-000001',
  project_name: '场景地图项目',
  owner_id: 'mock-user-operator',
  owner_name: '运营人员用户',
  start_date: '2026-05-01',
  end_date: '2026-12-31',
  description: '项目描述',
  data_display_config: {
    display_modules: [
      'overview_pie',
      'batch_completion',
      'batch_recognition_accuracy',
      'batch_annotation_item_accuracy',
    ],
    positive_result_codes: ['pass'],
    coverage_conditions: [
      {
        source_field_name: 'device_id',
        field_type: 'string',
        operator: '不为空',
        filter_value: '',
        filter_value_end: '',
        logic_relation: 'and',
        sort_order: 1,
      },
    ],
  },
  status: 'enabled',
  status_label: '启用',
  data_source_name: 'ODS_print_records',
  data_source_identifier: 'ODS_print_records',
  display_field_count: 2,
  annotation_item_count: 1,
  result_option_count: 3,
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-13T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-13T10:00:00',
}

const sampleDetail: ProjectDetail = {
  ...sampleProject,
  data_source: {
    id: 1,
    connection_code: 'ck_local',
    source_name: 'ODS_print_records',
    source_identifier: 'ODS_print_records',
    description: '字段由本地 mock 提供',
  },
  display_fields: [
    {
      id: 1,
      source_field_name: 'device_id',
      field_type: 'string',
      display_alias: '设备 ID',
      sort_order: 1,
    },
  ],
  annotation_items: [
    {
      id: 1,
      source_field_name: 'pred_industry',
      field_type: 'string',
      item_alias: '行业预测结果',
      sort_order: 1,
    },
  ],
  result_options: [
    { id: 1, result_name: '通过', result_code: 'pass', sort_order: 1 },
  ],
}

const stubs = {
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\')"><slot name="icon" /><slot /></button>',
  },
  'a-checkbox': {
    props: ['checked'],
    emits: ['update:checked'],
    template: '<input type="checkbox" :checked="checked" @change="$emit(\'update:checked\', $event.target.checked)" />',
  },
  'a-checkbox-group': {
    props: ['value', 'options'],
    emits: ['update:value', 'change'],
    template: '<div><button v-for="option in options || []" :key="option.value" type="button" @click="$emit(\'update:value\', [option.value]); $emit(\'change\', [option.value])">{{ option.label }}</button></div>',
  },
  'a-drawer': { props: ['open'], template: '<section v-if="open"><slot /></section>' },
  'a-empty': { props: ['description'], template: '<div>{{ description }}</div>' },
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': { template: '<label><slot /></label>' },
  'a-input': { props: ['value'], template: '<input :value="value" />' },
  'a-input-number': { props: ['value'], template: '<input :value="value" />' },
  'a-modal': { props: ['open'], template: '<section v-if="open"><slot /></section>' },
  'a-pagination': { template: '<nav />' },
  'a-range-picker': { template: '<input />' },
  'a-select': {
    props: ['value', 'options', 'placeholder'],
    emits: ['change', 'update:value'],
    template: `
      <div>
        <span v-if="placeholder">{{ placeholder }}</span>
        <button
          v-for="option in options || []"
          :key="option.value"
          type="button"
          @click="$emit('update:value', option.value); $emit('change', option.value)"
        >
          {{ option.label }}
        </button>
        <slot />
      </div>
    `,
  },
  'a-select-option': { props: ['value'], template: '<option><slot /></option>' },
  'a-space': { template: '<div><slot /></div>' },
  'a-spin': { template: '<div><slot /></div>' },
  'a-table': {
    props: ['dataSource'],
    template: '<table><tr v-for="row in dataSource" :key="row.id"><td>{{ row.source_field_name }}</td></tr></table>',
  },
  'a-tag': { template: '<span><slot /></span>' },
  'a-textarea': { props: ['value'], template: '<textarea :value="value"></textarea>' },
  'a-tooltip': { template: '<span><slot /></span>' },
  CheckCircleOutlined: { template: '<span />' },
  DeleteOutlined: { template: '<span />' },
  EditOutlined: { template: '<span />' },
  EyeOutlined: { template: '<span />' },
  HolderOutlined: { template: '<span />' },
  PlusOutlined: { template: '<span />' },
  ReloadOutlined: { template: '<span />' },
  StopOutlined: { template: '<span />' },
}

function makeDataTransfer() {
  const data: Record<string, string> = {}
  return {
    dropEffect: '',
    effectAllowed: '',
    getData: vi.fn((key: string) => data[key] ?? ''),
    setData: vi.fn((key: string, value: string) => {
      data[key] = value
    }),
  }
}

describe('ProjectInformationPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setSessionSnapshotForTest({
      authenticated: true,
      session: {
        user: { display_name: '管理员用户' },
        roles: [{ code: 'admin', name: '管理员' }],
        menus: [{ code: 'menu.information.projects' }],
        buttons: [
          { code: 'button.information.project.create' },
          { code: 'button.information.project.edit' },
          { code: 'button.information.project.status' },
          { code: 'button.information.project.delete' },
        ],
        apis: [],
      },
    })
    vi.mocked(projectApi.fetchDataSources).mockResolvedValue([
      {
        connection_code: 'ck_local',
        source_name: 'ODS_print_records',
        source_identifier: 'ODS_print_records',
        description: 'ODS 打印记录明细',
      },
    ])
    vi.mocked(projectApi.fetchProjectOwners).mockResolvedValue([
      {
        provider: 'mock',
        external_uid: 'mock-user-general',
        username: 'mock_general',
        display_name: '通用角色用户',
        title: '通用角色',
        department_name: ['场景地图平台', '通用用户组'],
        avatar: '',
        email: 'mock_general@example.com',
        phone: '',
        dingtalk_id: '',
        beisen_user_id: '',
        beisen_job_number: '',
      },
      {
        provider: 'mock',
        external_uid: 'mock-user-operator',
        username: 'mock_operator',
        display_name: '运营人员用户',
        title: '运营人员',
        department_name: ['场景地图平台', '运营组'],
        avatar: '',
        email: 'mock_operator@example.com',
        phone: '',
        dingtalk_id: '',
        beisen_user_id: '',
        beisen_job_number: '',
      },
      {
        provider: 'mock',
        external_uid: 'mock-user-admin',
        username: 'mock_admin',
        display_name: '管理员用户',
        title: '管理员',
        department_name: ['场景地图平台', '管理员组'],
        avatar: '',
        email: 'mock_admin@example.com',
        phone: '',
        dingtalk_id: '',
        beisen_user_id: '',
        beisen_job_number: '',
      },
    ])
    vi.mocked(projectApi.fetchProjects).mockResolvedValue({
      items: [sampleProject],
      total: 1,
    })
    vi.mocked(projectApi.fetchProjectOptions).mockResolvedValue([
      {
        id: sampleProject.id,
        name: sampleProject.project_name,
        project_code: sampleProject.project_code,
        owner_name: sampleProject.owner_name,
        status: sampleProject.status,
      },
    ])
    vi.mocked(projectApi.fetchProjectDetail).mockResolvedValue(sampleDetail)
    vi.mocked(projectApi.fetchDataSourceFields).mockResolvedValue([
      { source_field_name: 'device_id', field_type: 'string', default_label: '设备 ID(string)' },
      { source_field_name: 'pred_industry', field_type: 'string', default_label: '行业预测结果' },
    ])
    vi.mocked(projectApi.fetchProjectDataSourceFields).mockResolvedValue([
      { source_field_name: 'device_id', field_type: 'string', default_label: '设备 ID(string)' },
      { source_field_name: 'pred_industry', field_type: 'string', default_label: '行业预测结果' },
    ])
    vi.mocked(projectApi.disableProject).mockResolvedValue({
      code: 'OK',
      message: 'success',
      data: { status: 'disabled', status_label: '停用' },
      request_id: 'test-request',
    })
  })

  it('loads projects and renders project cards', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })

    await flushPromises()

    expect(projectApi.fetchDataSources).toHaveBeenCalledOnce()
    expect(projectApi.fetchProjectOwners).toHaveBeenCalledOnce()
    expect(projectApi.fetchProjects).toHaveBeenCalledWith({
      projectName: undefined,
      ownerName: undefined,
      createdBy: undefined,
      status: undefined,
      page: 1,
      pageSize: 12,
    })
    expect(wrapper.text()).toContain('场景地图项目')
    expect(wrapper.text()).toContain('项目负责人')
    expect(wrapper.text()).toContain('共 1 条')
    expect(wrapper.text()).not.toContain('通用角色用户')
  })

  it('renders prototype search placeholders', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })

    await flushPromises()

    expect(wrapper.text()).toContain('请选择或搜索项目名称')
    expect(wrapper.text()).toContain('请选择或搜索项目负责人')
    expect(wrapper.text()).toContain('请选择或搜索创建人')
  })

  it('keeps owner filter options aligned with visible project rows', async () => {
    vi.mocked(projectApi.fetchProjects).mockResolvedValue({
      items: [],
      total: 0,
    })
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })

    await flushPromises()

    expect(wrapper.text()).toContain('暂无项目信息')
    expect(wrapper.text()).not.toContain('通用角色用户')
    expect(wrapper.text()).not.toContain('运营人员用户')
    expect(wrapper.text()).not.toContain('管理员用户')
  })

  it('opens project form from create action', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('基础信息')
    expect(wrapper.text()).toContain('业务信息')
    expect(wrapper.text()).toContain('通用角色用户')
    expect(wrapper.text()).toContain('运营人员用户')
    expect(wrapper.text()).not.toContain('张三')
    expect(wrapper.text()).not.toContain('李四')
  })

  it('renders required project form errors next to fields before submit', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    const saveButton = wrapper.findAll('button').find((button) => button.text().trim() === '保存')
    await saveButton?.trigger('click')
    await flushPromises()

    expect(projectApi.createProject).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('请输入项目名称')
    expect(wrapper.text()).toContain('请输入项目负责人')
    expect(wrapper.text()).toContain('请选择项目时间范围')
    expect(wrapper.text()).toContain('请选择依赖数据源')
  })

  it('fills source description and field aliases from selected data source metadata', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    const sourceButton = wrapper.findAll('button').find((button) => button.text() === 'ODS_print_records')
    await sourceButton?.trigger('click')
    await flushPromises()

    const inputValues = wrapper
      .findAll('input')
      .map((input) => (input.element as HTMLInputElement).value)

    expect(projectApi.fetchDataSourceFields).toHaveBeenCalledWith('ODS_print_records', 'ck_local')
    expect(inputValues).toContain('ODS 打印记录明细')
    expect(inputValues).toContain('设备 ID')
    expect(inputValues).toContain('行业预测结果')
    expect(wrapper.findAll('.field-type-pill').map((item) => item.text())).toContain('string')
  })

  it('reorders selected display fields by drag and drop', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    const sourceButton = wrapper.findAll('button').find((button) => button.text() === 'ODS_print_records')
    await sourceButton?.trigger('click')
    await flushPromises()

    const checkboxes = wrapper.findAll('.field-picker-row input[type="checkbox"]')
    await checkboxes[0].setValue(true)
    await checkboxes[1].setValue(true)

    expect(wrapper.findAll('.field-tech-name strong').map((item) => item.text())).toEqual([
      'device_id',
      'pred_industry',
    ])

    const dataTransfer = makeDataTransfer()
    const rows = wrapper.findAll('.field-picker-row')
    const handles = wrapper.findAll('.field-drag-handle')
    await handles[1].trigger('dragstart', { dataTransfer })
    await rows[0].trigger('dragover', { dataTransfer })
    await rows[0].trigger('drop', { dataTransfer })
    await flushPromises()

    expect(wrapper.findAll('.field-tech-name strong').map((item) => item.text())).toEqual([
      'pred_industry',
      'device_id',
    ])
  })

  it('opens edit form with project data source field endpoint', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const editButton = wrapper.findAll('button').find((button) => button.text().includes('编辑'))
    await editButton?.trigger('click')
    await flushPromises()

    expect(projectApi.fetchProjectDetail).toHaveBeenCalledWith(1)
    expect(projectApi.fetchProjectDataSourceFields).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('基础信息')
    expect(wrapper.text()).toContain('业务信息')
  })

  it('does not call update API when edit payload is unchanged', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const editButton = wrapper.findAll('button').find((button) => button.text().includes('编辑'))
    await editButton?.trigger('click')
    await flushPromises()

    const saveButton = wrapper.findAll('button').find((button) => button.text().trim() === '保存')
    await saveButton?.trigger('click')
    await flushPromises()

    expect(projectApi.updateProject).not.toHaveBeenCalled()
  })

  it('disables enabled project and reloads list', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const disableButton = wrapper
      .find('.project-card-actions')
      .findAll('button')
      .find((button) => button.text().includes('停用'))
    await disableButton?.trigger('click')
    await flushPromises()

    expect(projectApi.disableProject).toHaveBeenCalledWith(1)
    expect(projectApi.fetchProjects).toHaveBeenCalledTimes(2)
  })
})
