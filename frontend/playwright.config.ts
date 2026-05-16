import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { defineConfig, devices } from '@playwright/test'

import {
  appendPlaywrightNoProxyEnv,
  applyPlaywrightLocalExternalDependencyEnv,
  loadPlaywrightLocalGeneratedEnv,
  loadPlaywrightLocalTestEnv,
  renderPlaywrightManagedEnv,
} from './config/testEnv'

const frontendDir = path.dirname(fileURLToPath(import.meta.url))
const rootDir = path.resolve(frontendDir, '..')
const initialTestEnv = loadPlaywrightLocalTestEnv()

renderPlaywrightManagedEnv(rootDir)
loadPlaywrightLocalGeneratedEnv(rootDir)
applyPlaywrightLocalExternalDependencyEnv()
appendPlaywrightNoProxyEnv()

const testEnv = loadPlaywrightLocalTestEnv()
const managedServer = initialTestEnv.managedServer
const { frontendPort, backendPort, baseURL, backendURL } = testEnv

const managedWebServer = managedServer
  ? [
      {
        command:
          `bash -lc 'cd .. && ` +
          `uv run python -c "import sys; sys.path.insert(0, \\"scripts\\"); ` +
          `from manager import config; config.render_env(\\"dev\\")" && ` +
          `cd backend && set -a && source .generated/env && set +a && ` +
          `SCENE_MAP_TEST_MODE=dev ` +
          `SCENE_MAP_AUTH_PROVIDER=unified ` +
          `SCENE_MAP_DATASOURCE_PROVIDER=clickhouse ` +
          `uv run uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}'`,
        url: `${backendURL}/api/health`,
        timeout: 120_000,
        reuseExistingServer: false,
      },
      {
        command:
          `SCENE_MAP_TEST_MODE=dev ` +
          `FRONTEND_STATIC_SERVER_PORT=${frontendPort} ` +
          `VITE_BACKEND_PROXY_TARGET=${backendURL} ` +
          `npm run dev -- --host 127.0.0.1 --port ${frontendPort}`,
        url: baseURL,
        timeout: 120_000,
        reuseExistingServer: false,
      },
    ]
  : undefined

export default defineConfig({
  testDir: '../tests',
  timeout: 120_000,
  expect: {
    timeout: 10_000,
  },
  fullyParallel: false,
  workers: 1,
  reporter: [['list'], ['html', { outputFolder: '../playwright-report', open: 'never' }]],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  ...(managedWebServer ? { webServer: managedWebServer } : {}),
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
})
