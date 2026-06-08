import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SceneImportModal from '../../src/pages/scene-information/SceneImportModal.vue'
import * as sceneApi from '../../src/api/sceneCategories'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

vi.mock('../../src/api/sceneCategories', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../src/api/sceneCategories')>()
  return {
    ...actual,
    downloadSceneCategoryImportTemplate: vi.fn(),
    validateSceneCategoryImportFile: vi.fn(),
    commitSceneCategoryImport: vi.fn(),
  }
})

const stubs = {
  'a-button': {
    props: ['href', 'target', 'loading'],
    emits: ['click'],
    template: `
      <button
        type="button"
        :data-href="href"
        :data-target="target"
        :data-loading="loading ? 'true' : 'false'"
        @click="$emit('click', $event)"
      >
        <slot name="icon" />
        <slot />
      </button>
    `,
  },
  'a-modal': { props: ['open'], template: '<section v-if="open"><slot /></section>' },
  'a-step': { template: '<div><slot /></div>' },
  'a-steps': { template: '<div><slot /></div>' },
  'a-table': { template: '<table />' },
  'a-tag': { template: '<span><slot /></span>' },
  'a-upload': { template: '<div><slot /></div>' },
  CloudDownloadOutlined: { template: '<span />' },
  DownOutlined: { template: '<span />' },
  FileExcelTwoTone: { template: '<span />' },
  LoadingOutlined: { template: '<span />' },
  SyncOutlined: { template: '<span />' },
  UpOutlined: { template: '<span />' },
  UploadOutlined: { template: '<span />' },
}

describe('SceneImportModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(sceneApi.downloadSceneCategoryImportTemplate).mockResolvedValue(new Blob(['template']))
  })

  it('downloads the template without using a navigation href', async () => {
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:scene-template'),
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    })
    const clickMock = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    const wrapper = mount(SceneImportModal, {
      props: { open: true, projectId: 1 },
      global: { stubs },
    })

    const downloadButton = wrapper.findAll('button').find((button) => button.text().includes('下载模板'))
    expect(downloadButton?.attributes('data-href')).toBeUndefined()
    expect(downloadButton?.attributes('data-target')).toBeUndefined()

    await downloadButton?.trigger('click')
    await flushPromises()

    expect(sceneApi.downloadSceneCategoryImportTemplate).toHaveBeenCalledOnce()
    expect(URL.createObjectURL).toHaveBeenCalledOnce()
    expect(clickMock).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:scene-template')

    clickMock.mockRestore()
  })
})
