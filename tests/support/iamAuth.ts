import { createCipheriv, randomBytes } from 'node:crypto'

import { expect, type APIRequestContext, type APIResponse, type Page } from '../playwright'

const IAM_PASSWORD_AES_KEY = Buffer.from('vWPkwWNCgcYzmTtFyTywQEDzxeorRLep', 'utf-8')
const OAUTH_SCOPE = 'openid profile'

export type AuthRoleCode = 'general' | 'operator' | 'admin'

type LoginPayload = {
  code?: number
  status?: string
  msg?: string
  error?: string
  data?: unknown
}

function requiredEnv(name: string): string {
  const value = process.env[name]
  if (!value) {
    throw new Error(`${name} is required for real auth Playwright tests`)
  }
  return value
}

function envOrDefault(name: string, fallback: string): string {
  return process.env[name] || fallback
}

function authBaseUrl(): string {
  return requiredEnv('SCENE_MAP_AUTH_BASE_URL').replace(/\/+$/, '')
}

function redirectUri(): string {
  if (process.env.SCENE_MAP_AUTH_TEST_REDIRECT_URI) {
    return process.env.SCENE_MAP_AUTH_TEST_REDIRECT_URI
  }
  const publicBaseUrl = process.env.PW_BASE_URL || requiredEnv('APP_PUBLIC_BASE_URL')
  return `${publicBaseUrl.replace(/\/+$/, '')}/api/auth/callback`
}

function roleEnvName(roleCode: AuthRoleCode, suffix: 'USERNAME' | 'PASSWORD'): string {
  return `SCENE_MAP_AUTH_TEST_${roleCode.toUpperCase()}_${suffix}`
}

function encryptIamPassword(password: string): string {
  const iv = randomBytes(16)
  const cipher = createCipheriv('aes-256-cbc', IAM_PASSWORD_AES_KEY, iv)
  const ciphertext = Buffer.concat([cipher.update(password, 'utf-8'), cipher.final()])
  return Buffer.concat([iv, ciphertext]).toString('base64')
}

function oauthParams(state: string): Record<string, string> {
  return {
    client_id: requiredEnv('SCENE_MAP_AUTH_CLIENT_ID'),
    redirect_uri: redirectUri(),
    response_type: 'code',
    scope: OAUTH_SCOPE,
    state,
  }
}

async function parseLoginPayload(response: APIResponse) {
  try {
    return (await response.json()) as LoginPayload
  } catch {
    throw new Error(`auth center login returned non-JSON response: HTTP ${response.status()}`)
  }
}

function unwrapAuthorizationCode(payload: LoginPayload): string {
  if (payload.status === 'ok' && typeof payload.data === 'string' && payload.data) {
    return payload.data
  }
  const message = String(payload.error || payload.msg || 'auth center login failed')
  throw new Error(`auth center login did not return authorization code: ${message}`)
}

async function requestAuthorizationCode(
  request: APIRequestContext,
  roleCode: AuthRoleCode,
  state: string,
): Promise<string> {
  const params = oauthParams(state)
  const baseURL = authBaseUrl()
  const username = requiredEnv(roleEnvName(roleCode, 'USERNAME'))
  const password = requiredEnv(roleEnvName(roleCode, 'PASSWORD'))

  const authorizeResponse = await request.get(`${baseURL}/login/oauth/authorize`, {
    params,
    failOnStatusCode: false,
  })
  expect(
    authorizeResponse.ok(),
    `auth center authorize failed: HTTP ${authorizeResponse.status()}`,
  ).toBe(true)

  const loginResponse = await request.post(`${baseURL}/api/login`, {
    params,
    data: {
      type: 'code',
      application: '',
      username,
      password: encryptIamPassword(password),
    },
    failOnStatusCode: false,
  })
  expect(loginResponse.ok(), `auth center login failed: HTTP ${loginResponse.status()}`).toBe(true)
  return unwrapAuthorizationCode(await parseLoginPayload(loginResponse))
}

export async function loginByRealAuth(
  page: Page,
  roleCode: AuthRoleCode,
  nextPath = '/information/projects',
) {
  const code = await requestAuthorizationCode(page.request, roleCode, nextPath)
  const callbackParams = new URLSearchParams({ code, state: nextPath })
  const callbackResponse = await page.request.get(`/api/auth/callback?${callbackParams}`, {
    maxRedirects: 0,
    failOnStatusCode: false,
  })
  expect([302, 303, 307, 308]).toContain(callbackResponse.status())

  const sessionResponse = await page.request.get('/api/session', { failOnStatusCode: false })
  expect(sessionResponse.ok(), `session check failed: HTTP ${sessionResponse.status()}`).toBe(true)
  const body = await sessionResponse.json()
  expect(body.data?.authenticated).toBe(true)
  expect(body.data?.session?.provider).toBe(envOrDefault('SCENE_MAP_AUTH_PROVIDER', 'unified'))

  await page.goto(nextPath)
  await expect(page).toHaveURL(new RegExp(nextPath.replace(/\//g, '\\/')))
  return body.data.session
}
