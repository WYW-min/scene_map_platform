import { computed, ref } from 'vue'
import { fetchSession, logout as logoutApi } from '../api/auth'
import type { PermissionResource, SessionSnapshot } from '../types/session'

const emptySession: SessionSnapshot = {
  authenticated: false,
  session: null,
}

export const sessionSnapshot = ref<SessionSnapshot>({ ...emptySession })
export const sessionLoading = ref(false)
let sessionLoaded = false

function resourceCode(item: PermissionResource): string {
  return String(item.code || item.uid || '')
}

function hasResource(items: PermissionResource[] | undefined, code: string): boolean {
  return Boolean(items?.some((item) => resourceCode(item) === code))
}

export const currentUserName = computed(() => {
  const user = sessionSnapshot.value.session?.user
  return String(user?.display_name || user?.name || '未登录')
})

export const currentRoleName = computed(() => {
  const role = sessionSnapshot.value.session?.roles?.[0]
  return String(role?.name || '')
})

export async function loadSession(force = false): Promise<SessionSnapshot> {
  if (sessionLoaded && !force) return sessionSnapshot.value
  sessionLoading.value = true
  try {
    sessionSnapshot.value = await fetchSession()
    sessionLoaded = true
    return sessionSnapshot.value
  } finally {
    sessionLoading.value = false
  }
}

export function setSessionSnapshotForTest(snapshot: SessionSnapshot): void {
  sessionSnapshot.value = snapshot
  sessionLoaded = true
}

export function clearSessionSnapshotForTest(): void {
  sessionSnapshot.value = { ...emptySession }
  sessionLoaded = false
}

export function hasMenu(code: string): boolean {
  return hasResource(sessionSnapshot.value.session?.menus, code)
}

export function hasButton(code: string): boolean {
  return hasResource(sessionSnapshot.value.session?.buttons, code)
}

export function hasApi(code: string): boolean {
  return hasResource(sessionSnapshot.value.session?.apis, code)
}

export async function logout(): Promise<void> {
  sessionSnapshot.value = await logoutApi()
  sessionLoaded = true
}
