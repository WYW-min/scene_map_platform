import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiPost, apiPostForm } from '../../src/api/client'

describe('api client', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('turns non-json gateway 413 responses into a readable upload error', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const fetchMock = vi.fn().mockResolvedValue({
      status: 413,
      json: vi.fn().mockRejectedValue(new SyntaxError('Unexpected token < in JSON')),
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiPostForm('/api/v1/files/scene-images', new FormData())).rejects.toThrow(
      '上传失败：当前网关上传限制可能小于系统配置，请联系管理员检查网关上传大小限制',
    )
  })

  it('logs request diagnostics for non-ok api responses without changing return value', async () => {
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      headers: { get: vi.fn(() => 'request-from-header') },
      json: vi.fn().mockResolvedValue({
        code: 'INTERNAL_ERROR',
        message: '服务异常',
        data: null,
        request_id: 'request-from-body',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const resp = await apiPost('/api/demo', { name: 'demo' })

    expect(resp.code).toBe('INTERNAL_ERROR')
    expect(warnSpy).toHaveBeenCalledWith(
      '[scene-map] 接口返回非成功结果',
      expect.objectContaining({
        path: '/api/demo',
        status: 500,
        request_id: 'request-from-body',
      }),
    )
  })
})
