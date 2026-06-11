export type ApiResponse<T> = {
  code: string
  message: string
  data: T
  request_id: string
}

export class ApiClientError extends Error {
  status: number
  path: string
  requestId: string

  constructor(message: string, options: { status: number; path: string; requestId?: string }) {
    super(message)
    this.name = 'ApiClientError'
    this.status = options.status
    this.path = options.path
    this.requestId = options.requestId || ''
  }
}

export async function apiGet<T>(path: string): Promise<ApiResponse<T>> {
  const resp = await fetch(path, { credentials: 'include' })
  return parseApiResponse<T>(resp, path)
}

export async function apiDownloadBlob(path: string): Promise<Blob> {
  const resp = await fetch(path, { credentials: 'include' })
  if (!resp.ok) {
    const error = new ApiClientError(apiResponseFallbackMessage(resp, path), {
      status: resp.status,
      path,
      requestId: responseRequestId(resp),
    })
    logApiDiagnostics('接口文件下载失败', {
      path,
      status: resp.status,
      request_id: error.requestId,
      message: error.message,
    })
    throw error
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
    const payload = await resp.json() as ApiResponse<T>
    const ok = typeof resp.ok === 'boolean' ? resp.ok : resp.status >= 200 && resp.status < 300
    if (!ok || payload.code !== 'OK') {
      logApiDiagnostics('接口返回非成功结果', {
        path,
        status: resp.status,
        code: payload.code,
        request_id: payload.request_id || responseRequestId(resp),
        message: payload.message,
      })
    }
    return payload
  } catch {
    const error = new ApiClientError(apiResponseFallbackMessage(resp, path), {
      status: resp.status,
      path,
      requestId: responseRequestId(resp),
    })
    logApiDiagnostics('接口响应解析失败', {
      path,
      status: resp.status,
      request_id: error.requestId,
      message: error.message,
    })
    throw error
  }
}

function responseRequestId(resp: Response): string {
  return resp.headers?.get('x-request-id') || ''
}

function logApiDiagnostics(title: string, detail: Record<string, unknown>) {
  if (!shouldLogApiDiagnostics()) return
  console.warn(`[scene-map] ${title}`, detail)
}

function shouldLogApiDiagnostics() {
  if (typeof window === 'undefined') return false
  const host = window.location.hostname
  return ['localhost', '127.0.0.1', '0.0.0.0'].includes(host) || host.startsWith('10.')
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
