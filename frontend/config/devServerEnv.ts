export const LOCAL_DEV_SERVER_ENV_KEYS = [
  'FRONTEND_STATIC_SERVER_PORT',
  'VITE_BACKEND_PROXY_TARGET',
] as const

export type LocalDevServerEnvKey = (typeof LOCAL_DEV_SERVER_ENV_KEYS)[number]

export interface LocalDevServerEnv {
  frontendPort: number
  backendProxyTarget: string
}

export function loadLocalDevServerEnv(
  env: NodeJS.ProcessEnv = process.env,
): LocalDevServerEnv {
  return {
    frontendPort: readPort(env, 'FRONTEND_STATIC_SERVER_PORT', 5173),
    backendProxyTarget: readString(
      env,
      'VITE_BACKEND_PROXY_TARGET',
      'http://127.0.0.1:8000',
    ),
  }
}

function readString(
  env: NodeJS.ProcessEnv,
  key: LocalDevServerEnvKey,
  fallback: string,
): string {
  const value = env[key]
  return value && value.trim() ? value.trim() : fallback
}

function readPort(
  env: NodeJS.ProcessEnv,
  key: LocalDevServerEnvKey,
  fallback: number,
): number {
  const rawValue = env[key]
  if (rawValue === undefined || rawValue.trim() === '') return fallback

  const value = Number(rawValue)
  if (!Number.isInteger(value) || value <= 0 || value > 65535) {
    throw new Error(`${key} must be a valid TCP port, received ${rawValue}`)
  }
  return value
}
