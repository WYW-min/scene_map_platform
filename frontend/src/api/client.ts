export type ApiResponse<T> = {
  code: string
  message: string
  data: T
  request_id: string
}

export async function apiGet<T>(path: string): Promise<ApiResponse<T>> {
  const resp = await fetch(path, { credentials: 'include' })
  return resp.json() as Promise<ApiResponse<T>>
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
  return resp.json() as Promise<ApiResponse<T>>
}

export async function apiPostForm<T>(path: string, body: FormData): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'POST',
    credentials: 'include',
    body,
  })
  return resp.json() as Promise<ApiResponse<T>>
}

export async function apiPatch<T>(path: string, body: unknown): Promise<ApiResponse<T>> {
  const resp = await fetch(path, {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return resp.json() as Promise<ApiResponse<T>>
}
