import { describe, expect, it } from 'vitest'
import { validateSceneImageFile } from '../../src/pages/scene-information/imageValidation'

const PNG_BYTES = new Uint8Array([
  0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a,
  0x00, 0x00, 0x00, 0x0d, 0x49, 0x48, 0x44, 0x52,
])

describe('scene image validation', () => {
  it('accepts png files detected by content bytes', async () => {
    const file = new File([PNG_BYTES], 'scene.png', { type: 'image/png' })

    await expect(validateSceneImageFile(file)).resolves.toEqual({
      valid: true,
      contentType: 'image/png',
    })
  })

  it('allows empty browser mime metadata when content and extension are valid', async () => {
    const file = new File([PNG_BYTES], 'scene.png', { type: '' })

    await expect(validateSceneImageFile(file)).resolves.toEqual({
      valid: true,
      contentType: 'image/png',
    })
  })

  it('rejects files whose content bytes are not an image', async () => {
    const file = new File(['not-a-real-image'], 'scene.png', { type: 'image/png' })

    await expect(validateSceneImageFile(file)).resolves.toMatchObject({
      valid: false,
      message: '不支持的图片类型',
    })
  })

  it('rejects files whose extension does not match detected content', async () => {
    const file = new File([PNG_BYTES], 'scene.jpg', { type: 'image/png' })

    await expect(validateSceneImageFile(file)).resolves.toMatchObject({
      valid: false,
      message: '图片文件后缀与内容不一致',
    })
  })

  it('rejects unsupported browser mime metadata', async () => {
    const file = new File([PNG_BYTES], 'scene.png', { type: 'text/plain' })

    await expect(validateSceneImageFile(file)).resolves.toMatchObject({
      valid: false,
      message: '仅支持上传 jpg、jpeg、png 图片',
    })
  })
})
