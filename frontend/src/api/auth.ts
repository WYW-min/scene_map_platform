import { apiGet, apiPost } from './client'
import type { SessionSnapshot } from '../types/session'

export type LoginRoleOption = {
  role_code: string
  role_name: string
  description: string
}

export type LoginOptions = {
  provider: string
  roles: LoginRoleOption[]
}

export async function fetchLoginOptions(): Promise<LoginOptions> {
  const resp = await apiGet<LoginOptions>('/api/auth/login-options')
  return resp.data
}

export async function fetchSession(): Promise<SessionSnapshot> {
  const resp = await apiGet<SessionSnapshot>('/api/session')
  return resp.data
}

export async function logout(): Promise<SessionSnapshot> {
  const resp = await apiPost<SessionSnapshot>('/api/auth/logout')
  return resp.data
}

export function loginUrl(roleCode: string, nextPath: string): string {
  const params = new URLSearchParams()
  if (roleCode) params.set('role_code', roleCode)
  params.set('next', nextPath || '/information')
  return `/api/auth/login?${params.toString()}`
}

export function redirectToLogin(roleCode: string, nextPath: string): void {
  window.location.href = loginUrl(roleCode, nextPath)
}

export function mockLoginUrl(nextPath: string): string {
  const params = new URLSearchParams()
  params.set('next', nextPath || '/information')
  return `/mock-login?${params.toString()}`
}

export function redirectToMockLogin(nextPath: string): void {
  window.location.href = mockLoginUrl(nextPath)
}
