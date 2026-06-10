export type ApiResponse<T> = {
  code: string
  message: string
  data: T
  request_id: string
}

export class ApiClientError extends Error {
  status: number
  path: string

  constructor(message: string, options: { status: number; path: string }) {
    super(message)
    this.name = 'ApiClientError'
    this.status = options.status
    this.path = options.path
  }
}

export async function apiGet<T>(path: string): Promise<ApiResponse<T>> {
  const resp = await fetch(path, { credentials: 'include' })
  return parseApiResponse<T>(resp, path)
}

export async function apiDownloadBlob(path: string): Promise<Blob> {
  const resp = await fetch(path, { credentials: 'include' })
  if (!resp.ok) {
    throw new Error(`Download failed: ${path}`)
  }
  return resp.blob()
}

export async function apiPost<T>(path: string, body?: unknown): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  })
  return parseApiResponse<T>(resp, path)
}

export async function apiPostForm<T>(path: string, body: FormData): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    body,
  })
  return parseApiResponse<T>(resp, path)
}

export async function apiPatch<T>(path: string, body: unknown): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return parseApiResponse<T>(resp, path)
}

export async function apiPatchForm<T>(path: string, body: FormData): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'PATCH',
    credentials: 'include',
    body,
  })
  return parseApiResponse<T>(resp, path)
}

async function parseApiResponse<T>(resp: Response, path: string): Promise<ApiResponse<T>> {
  try {
    return await resp.json() as ApiResponse<T>
  } catch {
    throw new ApiClientError(apiResponseFallbackMessage(resp, path), {
      status: resp.status,
      path,
    })
  }
}

function apiResponseFallbackMessage(resp: Response, path: string): string {
  if (resp.status === 413) {
    return '上传失败：当前网关上传限制可能小于系统配置，请联系管理员检查网关上传大小限制'
  }
  if (resp.status === 404) {
    return '接口不存在或网关未正确转发，请联系管理员检查服务配置'
  }
  if (resp.status >= 500) {
    return '服务暂时不可用，请稍后重试'
  }
  if (resp.status >= 400) {
    return '请求失败，请稍后重试'
  }
  return `接口响应格式异常：${path}`
}
