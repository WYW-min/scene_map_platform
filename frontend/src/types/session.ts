export type PermissionResource = {
  id?: number
  uid?: string
  code?: string
  name?: string
  route?: string
  method?: string
  [key: string]: unknown
}

export type SessionSnapshot = {
  authenticated: boolean
  session: {
    user?: Record<string, unknown>
    roles?: PermissionResource[]
    menus?: PermissionResource[]
    buttons?: PermissionResource[]
    apis?: PermissionResource[]
    provider?: string
    expires_at_epoch?: number
  } | null
}
