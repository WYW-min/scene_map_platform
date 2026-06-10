import { fileTypeFromBuffer } from 'file-type'

export type SceneImageContentType = 'image/jpeg' | 'image/png'

export type SceneImageValidationResult =
  | { valid: true; contentType: SceneImageContentType }
  | { valid: false; message: string }

const MAX_IMAGE_SIZE = 10 * 1024 * 1024
const IMAGE_TYPE_BY_EXTENSION: Record<string, SceneImageContentType> = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
}

export async function validateSceneImageFile(file: File): Promise<SceneImageValidationResult> {
  if (file.size > MAX_IMAGE_SIZE) {
    return { valid: false, message: '图片大小不能超过 10M' }
  }
  const extensionType = imageTypeFromFilename(file.name)
  if (!extensionType) {
    return { valid: false, message: '仅支持上传 jpg、jpeg、png 图片' }
  }
  const detectedType = await detectSceneImageContentType(file)
  if (!detectedType) {
    return { valid: false, message: '不支持的图片类型' }
  }
  if (extensionType !== detectedType) {
    return { valid: false, message: '图片文件后缀与内容不一致' }
  }
  const metadataType = normalizeImageContentType(file.type)
  if (file.type.trim() && !metadataType) {
    return { valid: false, message: '仅支持上传 jpg、jpeg、png 图片' }
  }
  if (metadataType && metadataType !== detectedType) {
    return { valid: false, message: '不支持的图片类型' }
  }
  return { valid: true, contentType: detectedType }
}

export async function detectSceneImageContentType(
  file: Blob,
): Promise<SceneImageContentType | null> {
  const detected = await fileTypeFromBuffer(await readBlobArrayBuffer(file))
  if (detected?.mime === 'image/png' || detected?.mime === 'image/jpeg') {
    return detected.mime
  }
  return null
}

function imageTypeFromFilename(filename: string): SceneImageContentType | null {
  const dotIndex = filename.lastIndexOf('.')
  if (dotIndex < 0) return null
  const suffix = filename.slice(dotIndex).toLowerCase()
  return IMAGE_TYPE_BY_EXTENSION[suffix] ?? null
}

function normalizeImageContentType(value: string): SceneImageContentType | null {
  const contentType = (value || '').split(';', 1)[0].trim().toLowerCase()
  if (!contentType) return null
  if (contentType === 'image/jpg') return 'image/jpeg'
  if (contentType === 'image/jpeg' || contentType === 'image/png') return contentType
  return null
}

function readBlobArrayBuffer(file: Blob): Promise<ArrayBuffer> {
  if (typeof file.arrayBuffer === 'function') {
    return file.arrayBuffer()
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      if (reader.result instanceof ArrayBuffer) {
        resolve(reader.result)
        return
      }
      reject(new Error('图片文件读取失败'))
    }
    reader.onerror = () => reject(reader.error || new Error('图片文件读取失败'))
    reader.readAsArrayBuffer(file)
  })
}
