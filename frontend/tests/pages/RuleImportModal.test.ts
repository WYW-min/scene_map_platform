import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RuleImportModal from '../../src/pages/standard-rules/RuleImportModal.vue'
import * as ruleApi from '../../src/api/standardRules'

const messageMock = vi.hoisted(() => ({
  error: vi.fn(),
  warning: vi.fn(),
}))

vi.mock('ant-design-vue', () => ({
  message: messageMock,
}))

vi.mock('../../src/api/standardRules', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../src/api/standardRules')>()
  return {
    ...actual,
    downloadStandardRuleImportTemplate: vi.fn(),
    validateStandardRuleImportFile: vi.fn(),
    validateStandardRuleImportRows: vi.fn(),
    commitStandardRuleImport: vi.fn(),
  }
})

const stubs = {
  'a-alert': { template: '<div><slot /></div>' },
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
  'a-input': { props: ['value'], template: '<input :value="value" />' },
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

describe('RuleImportModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(ruleApi.downloadStandardRuleImportTemplate).mockResolvedValue(
      new Blob(['template'], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
    )
  })

  it('downloads the template without using a navigation href', async () => {
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:standard-rule-template'),
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    })
    const clickMock = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)
    const wrapper = mount(RuleImportModal, {
      props: { open: true },
      global: { stubs },
    })

    const downloadButton = wrapper.findAll('button').find((button) => button.text().includes('下载模板'))
    expect(downloadButton?.attributes('data-href')).toBeUndefined()
    expect(downloadButton?.attributes('data-target')).toBeUndefined()

    await downloadButton?.trigger('click')
    await flushPromises()

    expect(ruleApi.downloadStandardRuleImportTemplate).toHaveBeenCalledOnce()
    expect(URL.createObjectURL).toHaveBeenCalledOnce()
    expect(clickMock).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:standard-rule-template')

    clickMock.mockRestore()
  })
})
