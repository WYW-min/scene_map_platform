import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiPostForm } from '../../src/api/client'

describe('api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('turns non-json gateway 413 responses into a readable upload error', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      status: 413,
      json: vi.fn().mockRejectedValue(new SyntaxError('Unexpected token < in JSON')),
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiPostForm('/api/v1/files/scene-images', new FormData())).rejects.toThrow(
      '上传失败：当前网关上传限制可能小于系统配置，请联系管理员检查网关上传大小限制',
    )
  })
})
