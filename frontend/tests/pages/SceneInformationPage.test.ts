import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SceneInformationPage from '../../src/pages/SceneInformationPage.vue'
import * as sceneApi from '../../src/api/sceneCategories'
import * as projectApi from '../../src/api/projects'
import type { SceneCategoryItem } from '../../src/api/sceneCategories'
import { clearProjectContextForTest } from '../../src/session/projectContext'
import { setSessionSnapshotForTest } from '../../src/session/sessionState'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', async (importOriginal) => {
  const actual = await importOriginal<typeof import('ant-design-vue')>()
  return {
    ...actual,
    message: messageMock,
    Modal: {
      confirm: vi.fn((options) => options.onOk?.()),
    },
  }
})

vi.mock('../../src/api/sceneCategories', () => ({
  sceneAreas: ['中国大陆', '中国非大陆', '海外'],
  sceneCategoryStatusOptions: [
    { value: 'draft', label: '草稿' },
    { value: 'official', label: '正式' },
  ],
  fetchProjectOptions: vi.fn(),
  fetchSceneCategories: vi.fn(),
  fetchLevel1Candidates: vi.fn(),
  fetchLevel2Candidates: vi.fn(),
  createSceneCategory: vi.fn(),
  updateSceneCategory: vi.fn(),
  deleteSceneCategory: vi.fn(),
  onlineSceneCategory: vi.fn(),
  offlineSceneCategory: vi.fn(),
  downloadSceneCategoryImportTemplate: vi.fn(),
  validateSceneCategoryImportFile: vi.fn(),
  commitSceneCategoryImport: vi.fn(),
}))

vi.mock('../../src/api/projects', () => ({
  fetchProjectOptions: vi.fn(),
}))

const sampleRow: SceneCategoryItem = {
  project_id: 1,
  project_code: 'PRJ-DEMO-2026-MAP-001',
  project_name: '客服语义场景地图',
  project_owner_name: '王运营',
  level_1_id: 1,
  level_1_code: 'PRJ-DEMO-2026-MAP-001.SCN1-20260518-0001',
  level_1_name: '交易服务',
  level_1_definition: '围绕订单、支付、物流等交易链路的服务场景',
  level_2_id: 1,
  level_2_code: 'PRJ-DEMO-2026-MAP-001.SCN2-20260518-0001',
  level_2_name: '订单咨询',
  level_2_definition: '用户对订单状态和履约进度的咨询',
  level_3_id: 1,
  level_3_code: 'PRJ-DEMO-2026-MAP-001.SCN3-20260518-0001',
  level_3_name: '物流进度查询',
  level_3_definition: '识别用户查询物流节点、派送状态和预计送达时间的表达',
  keywords: ['物流', '派送'],
  area: '中国大陆',
  status: 'draft',
  status_label: '草稿',
  remark: '自测样例',
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-18T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-18T10:00:00',
}

const stubs = {
  'a-alert': { template: '<div><slot /></div>' },
  'a-button': {
    emits: ['click'],
    template: '<button type="button" @click="$emit(\'click\')"><slot name="icon" /><slot /></button>',
  },
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': { template: '<label><slot /></label>' },
  'a-input': { props: ['value'], template: '<input :value="value" />' },
  'a-modal': { props: ['open'], template: '<section v-if="open"><slot /></section>' },
  'a-pagination': { template: '<nav />' },
  'a-radio-button': { template: '<button type="button"><slot /></button>' },
  'a-radio-group': { template: '<div><slot /></div>' },
  'a-select': { template: '<select><slot /></select>' },
  'a-select-option': { template: '<option><slot /></option>' },
  'a-space': { template: '<div><slot /></div>' },
  'a-step': { template: '<div><slot /></div>' },
  'a-steps': { template: '<div><slot /></div>' },
  'a-tag': { template: '<span><slot /></span>' },
  'a-table': {
    props: ['columns', 'dataSource'],
    template: `
      <table>
        <tbody>
          <tr v-for="(record, index) in dataSource" :key="record.level_3_id">
            <td v-for="column in columns" :key="column.key" :class="column.className">
              <slot name="bodyCell" :column="column" :record="record" :index="index">
                {{ column.dataIndex ? record[column.dataIndex] : '' }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    `,
  },
  'a-textarea': { props: ['value'], template: '<textarea :value="value"></textarea>' },
  'a-tooltip': { template: '<span><slot /></span>' },
  'a-upload': { template: '<div><slot /></div>' },
  SceneImagePicker: { template: '<div />' },
  PlusOutlined: { template: '<span />' },
  UploadOutlined: { template: '<span />' },
}

describe('SceneInformationPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    clearProjectContextForTest()
    setSessionSnapshotForTest({
      authenticated: true,
      session: {
        user: { display_name: '管理员用户' },
        roles: [{ code: 'admin', name: '管理员' }],
        menus: [{ code: 'menu.information.scenes' }],
        buttons: [
          { code: 'button.information.scene.create' },
          { code: 'button.information.scene.import' },
          { code: 'button.information.scene.edit' },
          { code: 'button.information.scene.status' },
          { code: 'button.information.scene.delete' },
        ],
        apis: [],
      },
    })
    vi.mocked(projectApi.fetchProjectOptions).mockResolvedValue([
      {
        id: 1,
        name: '客服语义场景地图',
        project_code: 'PRJ-DEMO-2026-MAP-001',
        owner_name: '王运营',
        status: 'enabled',
      },
    ])
    vi.mocked(sceneApi.fetchSceneCategories).mockResolvedValue({
      items: [sampleRow],
      total: 1,
    })
    vi.mocked(sceneApi.fetchLevel1Candidates).mockResolvedValue([
      { id: 1, name: '交易服务', definition: '交易链路' },
    ])
    vi.mocked(sceneApi.fetchLevel2Candidates).mockResolvedValue([
      { id: 1, name: '订单咨询', definition: '订单链路' },
    ])
  })

  it('loads projects and renders scene category rows', async () => {
    const wrapper = mount(SceneInformationPage, { global: { stubs } })

    await flushPromises()

    expect(projectApi.fetchProjectOptions).toHaveBeenCalledOnce()
    expect(sceneApi.fetchSceneCategories).toHaveBeenCalledWith({
      projectId: 1,
      page: 1,
      pageSize: 200,
    })
    expect(sceneApi.fetchSceneCategories).toHaveBeenCalledWith({
      projectId: 1,
      level1Name: undefined,
      level2Name: undefined,
      level3Name: undefined,
      createdBy: undefined,
      area: undefined,
      status: undefined,
      page: 1,
      pageSize: 10,
    })
    expect(wrapper.text()).toContain('场景分类列表')
    expect(wrapper.text()).toContain('物流进度查询')
    expect(wrapper.text()).toContain('草稿')
    expect(wrapper.text()).toContain('2026-05-18 18:00')
    expect(wrapper.find('td.scene-actions-column').exists()).toBe(true)
  })

  it('loads level candidates when opening create wizard', async () => {
    const wrapper = mount(SceneInformationPage, { global: { stubs } })
    await flushPromises()

    const createButton = wrapper
      .findAll('button')
      .find((button) => button.text().includes('快速创建'))
    await createButton?.trigger('click')
    await flushPromises()

    expect(sceneApi.fetchLevel1Candidates).toHaveBeenCalledWith(1)
    expect(sceneApi.fetchLevel2Candidates).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('交易链路')
  })

  it('does not call update API when edit payload is unchanged', async () => {
    const wrapper = mount(SceneInformationPage, { global: { stubs } })
    await flushPromises()

    const editButton = wrapper.findAll('button').find((button) => button.text().includes('编辑'))
    await editButton?.trigger('click')
    await flushPromises()

    const saveButton = wrapper.findAll('button').find((button) => button.text().trim() === '保存')
    await saveButton?.trigger('click')
    await flushPromises()

    expect(sceneApi.updateSceneCategory).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'info',
      content: '未检测到变更',
      key: 'scene-map-feedback-scene-edit-submit',
      duration: undefined,
    })
  })
})
