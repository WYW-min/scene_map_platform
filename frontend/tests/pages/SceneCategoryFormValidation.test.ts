import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SceneCreateModal from '../../src/pages/scene-information/SceneCreateModal.vue'
import SceneEditModal from '../../src/pages/scene-information/SceneEditModal.vue'
import type { SceneCategoryItem } from '../../src/api/sceneCategories'

const apiMock = vi.hoisted(() => ({
  createSceneCategory: vi.fn(),
  fetchLevel1Candidates: vi.fn(),
  fetchLevel2Candidates: vi.fn(),
  updateSceneCategory: vi.fn(),
}))

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  info: vi.fn(),
  open: vi.fn(),
  success: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('../../src/api/sceneCategories', () => ({
  ...apiMock,
  sceneAreas: ['中国大陆', '中国非大陆', '海外'],
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

const stubs = {
  'a-modal': {
    props: ['open'],
    emits: ['update:open'],
    template: '<section v-if="open"><slot /></section>',
  },
  'a-button': {
    props: ['loading'],
    emits: ['click'],
    template: '<button type="button" :disabled="loading" @click="$emit(\'click\')"><slot /></button>',
  },
  'a-form': { template: '<form><slot /></form>' },
  'a-form-item': {
    props: ['label'],
    template: '<label><span>{{ label }}</span><slot /></label>',
  },
  'a-input': {
    props: ['value', 'placeholder'],
    emits: ['update:value'],
    template: '<input :placeholder="placeholder" :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-textarea': {
    props: ['value'],
    emits: ['update:value'],
    template: '<textarea :value="value ?? \'\'" @input="$emit(\'update:value\', $event.target.value)" />',
  },
  'a-select': {
    props: ['value'],
    emits: ['update:value', 'change'],
    template: '<select :value="value ?? \'\'" @change="$emit(\'update:value\', $event.target.value); $emit(\'change\', $event.target.value)"><slot /></select>',
  },
  'a-select-option': {
    props: ['value'],
    template: '<option :value="value"><slot /></option>',
  },
  'a-radio-button': { template: '<button type="button"><slot /></button>' },
  'a-radio-group': { template: '<div><slot /></div>' },
  'a-step': { template: '<div><slot /></div>' },
  'a-steps': { template: '<div><slot /></div>' },
}

const sampleRecord: SceneCategoryItem = {
  project_id: 1,
  project_code: 'PRJ-DEMO-001',
  project_name: '场景地图项目',
  project_owner_name: '运营人员用户',
  level_1_id: 11,
  level_1_code: 'SCN1-1',
  level_1_name: '交易服务',
  level_1_definition: '一级定义',
  level_2_id: 22,
  level_2_code: 'SCN2-1',
  level_2_name: '订单咨询',
  level_2_definition: '二级定义',
  level_3_id: 33,
  level_3_code: 'SCN3-1',
  level_3_name: '物流进度查询',
  level_3_definition: '三级定义',
  keywords: ['物流'],
  area: '中国大陆',
  remark: '',
  created_by_id: 'mock-user-admin',
  created_by: '管理员用户',
  created_at: '2026-05-18T10:00:00',
  updated_by_id: 'mock-user-admin',
  updated_by: '管理员用户',
  updated_at: '2026-05-18T10:00:00',
}

describe('Scene category form validation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiMock.fetchLevel1Candidates.mockResolvedValue([])
    apiMock.fetchLevel2Candidates.mockResolvedValue([])
  })

  it('renders create step errors under the first-step fields', async () => {
    const wrapper = mount(SceneCreateModal, {
      props: {
        open: false,
        projectId: 1,
        projectName: '场景地图项目',
        projectCode: 'PRJ-DEMO-001',
      },
      global: { stubs },
    })
    await wrapper.setProps({ open: true })
    await flushPromises()

    await wrapper.findAll('button').find((item) => item.text().includes('下一步'))!.trigger('click')
    await flushPromises()

    expect(apiMock.createSceneCategory).not.toHaveBeenCalled()
    expect(messageMock.open).toHaveBeenCalledWith({
      type: 'warning',
      content: '请修正红字提示项',
      key: 'scene-map-feedback-scene-create-step',
      duration: undefined,
    })
    expect(wrapper.text()).toContain('请填写一级分类名称')
    expect(wrapper.text()).toContain('请填写一级分类定义')
  })

  it('renders edit errors under changed empty fields', async () => {
    const wrapper = mount(SceneEditModal, {
      props: {
        open: true,
        record: sampleRecord,
        project: {
          id: 1,
          name: '场景地图项目',
          project_code: 'PRJ-DEMO-001',
          owner_name: '运营人员用户',
          status: 'enabled',
        },
      },
      global: { stubs },
    })
    await flushPromises()

    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('')
    await inputs[1].setValue('')
    await inputs[2].setValue('')
    await wrapper.findAll('button').find((item) => item.text().includes('保存'))!.trigger('click')
    await flushPromises()

    expect(apiMock.updateSceneCategory).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('请填写三级分类名称')
    expect(wrapper.text()).toContain('请填写三级分类定义')
    expect(wrapper.text()).toContain('请填写场景关键词')
  })
})
