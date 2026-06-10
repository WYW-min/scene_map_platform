import { ApiClientError, apiPost, apiPostForm } from './client'

export type FileAssetItem = {
  file_code: string
  url: string
  original_filename: string
  content_type: string
  file_size_bytes: number
}

export type SceneImageDraft = FileAssetItem & {
  is_local?: boolean
  local_file?: File
}

export async function uploadSceneImage(file: File): Promise<FileAssetItem> {
  const form = new FormData()
  form.append('file', file)
  let resp
  try {
    resp = await apiPostForm<FileAssetItem>('/api/v1/files/scene-images', form)
  } catch (error) {
    await reportUploadFailureIfNeeded(file, error)
    throw error
  }
  if (resp.code !== 'OK') {
    throw new Error(resp.message || '图片上传失败')
  }
  return resp.data
}

export async function discardFileAsset(fileCode: string): Promise<boolean> {
  const resp = await apiPost<{ discarded: boolean }>(`/api/v1/files/${fileCode}/discard`)
  if (resp.code !== 'OK') {
    throw new Error(resp.message || '临时图片清理失败')
  }
  return resp.data.discarded
}

async function reportUploadFailureIfNeeded(file: File, error: unknown) {
  if (!(error instanceof ApiClientError) || error.status !== 413) return
  try {
    await apiPost('/api/v1/files/upload-failures', {
      action: 'upload_scene_image',
      endpoint: error.path,
      status_code: error.status,
      message: error.message,
      filename: file.name,
      content_type: file.type,
      file_size_bytes: file.size,
      failure_stage: 'gateway',
    })
  } catch {
    // 上报失败不能覆盖用户真正需要看到的上传失败原因。
  }
}
