import { afterEach, describe, expect, it, vi } from 'vitest'
import { uploadSceneImage } from '../../src/api/files'

function okResponse(data: unknown = { recorded: true }) {
  return {
    status: 200,
    json: vi.fn().mockResolvedValue({
      code: 'OK',
      message: 'success',
      data,
      request_id: 'test-request',
    }),
  }
}

describe('file api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('reports gateway rejected image uploads with a small json request', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({
        status: 413,
        json: vi.fn().mockRejectedValue(new SyntaxError('Unexpected token < in JSON')),
      })
      .mockResolvedValueOnce(okResponse())
    vi.stubGlobal('fetch', fetchMock)

    const file = new File(['image-bytes'], 'scene.png', { type: 'image/png' })

    await expect(uploadSceneImage(file)).rejects.toThrow('当前网关上传限制可能小于系统配置')
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/files/upload-failures')
    expect(fetchMock.mock.calls[1][1]).toMatchObject({
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    })
    expect(JSON.parse(String(fetchMock.mock.calls[1][1].body))).toMatchObject({
      action: 'upload_scene_image',
      endpoint: '/api/v1/files/scene-images',
      status_code: 413,
      filename: 'scene.png',
      content_type: 'image/png',
      failure_stage: 'gateway',
    })
  })
})
