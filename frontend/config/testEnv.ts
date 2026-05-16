import { spawnSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'

export const PLAYWRIGHT_LOCAL_TEST_ENV_KEYS = [
  'SCENE_MAP_TEST_MODE',
  'PW_TEST_MODE',
  'PW_BASE_URL',
  'PW_FRONTEND_PORT',
  'PW_BACKEND_PORT',
  'PW_BACKEND_URL',
  'SCENE_MAP_AUTH_PROVIDER',
  'SCENE_MAP_DATASOURCE_PROVIDER',
  'NO_PROXY',
  'no_proxy',
] as const

export type PlaywrightLocalTestEnvKey = (typeof PLAYWRIGHT_LOCAL_TEST_ENV_KEYS)[number]

export interface PlaywrightLocalTestEnv {
  testMode: 'dev'
  managedServer: boolean
  frontendPort: number
  backendPort: number
  baseURL: string
  backendURL: string
}

export function loadPlaywrightLocalTestEnv(
  env: NodeJS.ProcessEnv = process.env,
): PlaywrightLocalTestEnv {
  const testMode = env.SCENE_MAP_TEST_MODE || env.PW_TEST_MODE || 'dev'
  if (testMode !== 'dev') {
    throw new Error(
      `Playwright automation only supports local dev; received SCENE_MAP_TEST_MODE=${testMode}`,
    )
  }

  const frontendPort = readPort(env, 'PW_FRONTEND_PORT', 15173)
  const backendPort = readPort(env, 'PW_BACKEND_PORT', 18080)
  const baseURL = readString(env, 'PW_BASE_URL', `http://127.0.0.1:${frontendPort}`)
  const backendURL = readString(env, 'PW_BACKEND_URL', `http://127.0.0.1:${backendPort}`)

  return {
    testMode,
    managedServer: !env.PW_BASE_URL,
    frontendPort,
    backendPort,
    baseURL,
    backendURL,
  }
}

export function applyPlaywrightLocalExternalDependencyEnv(
  env: NodeJS.ProcessEnv = process.env,
): void {
  env.SCENE_MAP_TEST_MODE = 'dev'
  env.SCENE_MAP_AUTH_PROVIDER = 'unified'
  env.SCENE_MAP_DATASOURCE_PROVIDER = 'clickhouse'
}

export function appendPlaywrightNoProxyEnv(
  env: NodeJS.ProcessEnv = process.env,
  hosts = '127.0.0.1,localhost',
): void {
  env.NO_PROXY = [env.NO_PROXY, hosts].filter(Boolean).join(',')
  env.no_proxy = [env.no_proxy, hosts].filter(Boolean).join(',')
}

export function renderPlaywrightManagedEnv(rootDir: string): void {
  const result = spawnSync(
    'uv',
    [
      'run',
      'python',
      '-c',
      [
        'import sys',
        'sys.path.insert(0, "scripts")',
        'from manager import config',
        'config.render_env("dev")',
      ].join('; '),
    ],
    {
      cwd: rootDir,
      encoding: 'utf-8',
    },
  )
  if (result.status !== 0) {
    throw new Error(
      `failed to render Playwright dev env: ${result.stderr || result.stdout || result.status}`,
    )
  }
}

export function loadPlaywrightLocalGeneratedEnv(
  rootDir: string,
  env: NodeJS.ProcessEnv = process.env,
): void {
  loadEnvFile(path.join(rootDir, 'backend/.generated/env'), env)
  loadEnvFile(path.join(rootDir, 'frontend/.generated/env'), env)
  loadEnvFile(path.join(rootDir, 'backend/.env'), env)
}

function loadEnvFile(filePath: string, env: NodeJS.ProcessEnv): void {
  if (!existsSync(filePath)) return
  for (const rawLine of readFileSync(filePath, 'utf-8').split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || !line.includes('=')) continue
    const index = line.indexOf('=')
    const key = line.slice(0, index).trim()
    let value = line.slice(index + 1).trim()
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1)
    }
    if (key && env[key] === undefined) {
      env[key] = value
    }
  }
}

function readString(
  env: NodeJS.ProcessEnv,
  key: PlaywrightLocalTestEnvKey,
  fallback: string,
): string {
  const value = env[key]
  return value && value.trim() ? value.trim() : fallback
}

function readPort(
  env: NodeJS.ProcessEnv,
  key: PlaywrightLocalTestEnvKey,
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
