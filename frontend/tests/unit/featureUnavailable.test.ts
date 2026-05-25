import { describe, expect, it, vi } from 'vitest'
import { showFeatureUnavailable } from '../../src/utils/featureUnavailable'

const messageOpenMock = vi.hoisted(() => vi.fn())

vi.mock('ant-design-vue', () => ({
  message: {
    open: messageOpenMock,
  },
}))

describe('showFeatureUnavailable', () => {
  it('shows a shared placeholder message with a stable key', () => {
    showFeatureUnavailable()

    expect(messageOpenMock).toHaveBeenCalledWith({
      type: 'info',
      content: '该功能暂未开发',
      key: 'feature-unavailable',
      duration: undefined,
    })
  })
})
