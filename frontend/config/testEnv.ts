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
  'APP_PUBLIC_BASE_URL',
  'SCENE_MAP_BACKEND_CONFIG_FORMAT',
  'SCENE_MAP_LOCAL_CONFIG_PATH',
  'SCENE_MAP_AUTH_PROVIDER',
  'SCENE_MAP_DATASOURCE_DEFAULT',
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

export function applyPlaywrightLocalTestEnv(
  env: NodeJS.ProcessEnv = process.env,
): void {
  env.SCENE_MAP_TEST_MODE = 'dev'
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
        'config.render_env("dev", runtime_overrides=config.EXTERNAL_TEST_RUNTIME_OVERRIDES)',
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
  loadEnvFile(path.join(rootDir, 'backend/.generated/bootstrap.env'), env)
  loadEnvFile(path.join(rootDir, 'frontend/.generated/env'), env)
  loadEnvFile(path.join(rootDir, 'backend/.env'), env)
  loadBackendConfigForLocalTests(rootDir, env)
  loadLocalTestConfigEnv(rootDir, env)
}

function loadLocalTestConfigEnv(rootDir: string, env: NodeJS.ProcessEnv): void {
  const result = spawnSync(
    'uv',
    [
      'run',
      'python',
      '-c',
      [
        'import json',
        'import sys',
        'sys.path.insert(0, "scripts")',
        'from manager import config',
        'cfg = config.load_config("dev")',
        'print(json.dumps(config.local_test_auth_account_env(cfg), ensure_ascii=False))',
      ].join('; '),
    ],
    {
      cwd: rootDir,
      encoding: 'utf-8',
    },
  )
  if (result.status !== 0) {
    throw new Error(
      `failed to load local test config env: ${result.stderr || result.stdout || result.status}`,
    )
  }
  const values = JSON.parse(result.stdout || '{}') as Record<string, string>
  for (const [key, value] of Object.entries(values)) {
    if (value && !env[key]?.trim()) {
      env[key] = value
    }
  }
}

function loadBackendConfigForLocalTests(rootDir: string, env: NodeJS.ProcessEnv): void {
  const configFormat = (env.SCENE_MAP_BACKEND_CONFIG_FORMAT || 'toml').trim().toLowerCase()
  const localPath = env.SCENE_MAP_LOCAL_CONFIG_PATH
  const filePath = localPath
    ? path.resolve(rootDir, 'backend', localPath)
    : path.join(rootDir, `backend/.generated/backend.${configFormat === 'yaml' ? 'yaml' : configFormat}`)
  if (!existsSync(filePath)) return
  const content = readFileSync(filePath, 'utf-8')
  const valueByPath = parseFlatConfigValues(content, configFormat)
  const mapping: Record<string, string> = {
    'auth.provider': 'SCENE_MAP_AUTH_PROVIDER',
    'app.public_base_url': 'APP_PUBLIC_BASE_URL',
    'auth.unified.base_url': 'SCENE_MAP_AUTH_BASE_URL',
    'auth.unified.client_id': 'SCENE_MAP_AUTH_CLIENT_ID',
    'auth.unified.client_secret': 'SCENE_MAP_AUTH_CLIENT_SECRET',
    'datasource.default_connection': 'SCENE_MAP_DATASOURCE_DEFAULT',
  }
  for (const [source, target] of Object.entries(mapping)) {
    const value = valueByPath[source]
    if (value !== undefined && env[target] === undefined) {
      env[target] = value
    }
  }
}

function parseFlatConfigValues(content: string, configFormat: string): Record<string, string> {
  if (configFormat === 'json') {
    return flattenObject(JSON.parse(content) as Record<string, unknown>)
  }
  if (configFormat === 'yaml') {
    return parseFlatYamlValues(content)
  }
  return parseFlatTomlValues(content)
}

function parseFlatTomlValues(content: string): Record<string, string> {
  const values: Record<string, string> = {}
  let section = ''
  for (const rawLine of content.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#')) continue
    const sectionMatch = line.match(/^\[([A-Za-z0-9_.-]+)]$/)
    if (sectionMatch) {
      section = sectionMatch[1]
      continue
    }
    const index = line.indexOf('=')
    if (index < 0) continue
    const key = line.slice(0, index).trim()
    const value = parseTomlScalar(line.slice(index + 1).trim())
    values[section ? `${section}.${key}` : key] = value
  }
  return values
}

function parseFlatYamlValues(content: string): Record<string, string> {
  const values: Record<string, string> = {}
  const stack: Array<{ indent: number; key: string }> = []
  for (const rawLine of content.split(/\r?\n/)) {
    if (!rawLine.trim() || rawLine.trimStart().startsWith('#')) continue
    const indent = rawLine.match(/^ */)?.[0].length ?? 0
    const line = rawLine.trim()
    const index = line.indexOf(':')
    if (index < 0) continue
    const key = line.slice(0, index).trim()
    const rawValue = line.slice(index + 1).trim()
    while (stack.length && stack[stack.length - 1].indent >= indent) {
      stack.pop()
    }
    if (!rawValue) {
      stack.push({ indent, key })
      continue
    }
    const pathKey = [...stack.map((item) => item.key), key].join('.')
    values[pathKey] = parseYamlScalar(rawValue)
  }
  return values
}

function flattenObject(data: Record<string, unknown>, prefix = ''): Record<string, string> {
  const values: Record<string, string> = {}
  for (const [key, value] of Object.entries(data)) {
    const pathKey = prefix ? `${prefix}.${key}` : key
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      Object.assign(values, flattenObject(value as Record<string, unknown>, pathKey))
    } else if (value !== undefined && value !== null) {
      values[pathKey] = String(value)
    }
  }
  return values
}

function parseTomlScalar(rawValue: string): string {
  if (rawValue.startsWith('"') && rawValue.endsWith('"')) {
    return JSON.parse(rawValue) as string
  }
  return rawValue
}

function parseYamlScalar(rawValue: string): string {
  if (rawValue.startsWith('"') && rawValue.endsWith('"')) {
    return JSON.parse(rawValue) as string
  }
  if (rawValue === 'true' || rawValue === 'false') {
    return rawValue
  }
  return rawValue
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
