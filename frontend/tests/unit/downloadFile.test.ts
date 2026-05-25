import { describe, expect, it, vi } from 'vitest'
import { saveBlobAsFile } from '../../src/utils/downloadFile'

describe('saveBlobAsFile', () => {
  it('uses a temporary download link without navigating the current page', () => {
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:download-file'),
    })
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    })
    const clickMock = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined)

    saveBlobAsFile(new Blob(['content']), 'template.xlsx')

    expect(URL.createObjectURL).toHaveBeenCalledOnce()
    expect(clickMock).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:download-file')

    clickMock.mockRestore()
  })
})
