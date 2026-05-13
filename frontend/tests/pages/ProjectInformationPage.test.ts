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
  owner_id: 'owner-1',
  owner_name: '王运营',
  start_date: '2026-05-01',
  end_date: '2026-12-31',
  description: '项目描述',
  status: 'enabled',
  status_label: '启用',
  data_source_name: 'ODS_print_records',
  data_source_table: 'ODS_print_records',
  display_field_count: 2,
  annotation_item_count: 1,
  result_option_count: 3,
  created_by: 'system',
  created_at: '2026-05-13T10:00:00',
  updated_by: 'system',
  updated_at: '2026-05-13T10:00:00',
}

const sampleDetail: ProjectDetail = {
  ...sampleProject,
  data_source: {
    id: 1,
    source_type: 'clickhouse',
    source_name: 'ODS_print_records',
    source_table: 'ODS_print_records',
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
  'a-checkbox': { template: '<input type="checkbox" />' },
  'a-drawer': { props: ['open'], template: '<section v-if="open"><slot /></section>' },
  'a-empty': { props: ['description'], template: '<div>{{ description }}</div>' },
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': { template: '<label><slot /></label>' },
  'a-input': { props: ['value'], template: '<input :value="value" />' },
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
  PlusOutlined: { template: '<span />' },
  ReloadOutlined: { template: '<span />' },
  StopOutlined: { template: '<span />' },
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
        source_type: 'clickhouse',
        source_name: 'ODS_print_records',
        source_table: 'ODS_print_records',
        description: 'ODS 打印记录明细',
      },
    ])
    vi.mocked(projectApi.fetchProjects).mockResolvedValue({
      items: [sampleProject],
      total: 1,
    })
    vi.mocked(projectApi.fetchProjectDetail).mockResolvedValue(sampleDetail)
    vi.mocked(projectApi.fetchDataSourceFields).mockResolvedValue([
      { source_field_name: 'device_id', field_type: 'string', default_label: '设备 ID' },
      { source_field_name: 'pred_industry', field_type: 'string', default_label: '行业预测结果' },
    ])
    vi.mocked(projectApi.fetchProjectDataSourceFields).mockResolvedValue([
      { source_field_name: 'device_id', field_type: 'string', default_label: '设备 ID' },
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
  })

  it('renders prototype search placeholders', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })

    await flushPromises()

    expect(wrapper.text()).toContain('请选择或搜索项目名称')
    expect(wrapper.text()).toContain('请选择或搜索项目负责人')
    expect(wrapper.text()).toContain('请选择或搜索创建人')
  })

  it('opens project form from create action', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('新增项目'))
    await createButton?.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('基础信息')
    expect(wrapper.text()).toContain('业务信息')
  })

  it('fills source description and field aliases from selected data source metadata', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper.findAll('button').find((button) => button.text().includes('新增项目'))
    await createButton?.trigger('click')
    await flushPromises()

    const sourceButton = wrapper.findAll('button').find((button) => button.text() === 'ODS_print_records')
    await sourceButton?.trigger('click')
    await flushPromises()

    const inputValues = wrapper
      .findAll('input')
      .map((input) => (input.element as HTMLInputElement).value)

    expect(projectApi.fetchDataSourceFields).toHaveBeenCalledWith('ODS_print_records')
    expect(inputValues).toContain('ODS 打印记录明细')
    expect(inputValues).toContain('设备 ID')
    expect(inputValues).toContain('行业预测结果')
    expect(wrapper.find('.field-tech-name span').exists()).toBe(false)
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

  it('disables enabled project and reloads list', async () => {
    const wrapper = mount(ProjectInformationPage, { global: { stubs } })
    await flushPromises()

    const disableButton = wrapper.findAll('button').find((button) => button.text().includes('停用'))
    await disableButton?.trigger('click')
    await flushPromises()

    expect(projectApi.disableProject).toHaveBeenCalledWith(1)
    expect(projectApi.fetchProjects).toHaveBeenCalledTimes(4)
  })
})
