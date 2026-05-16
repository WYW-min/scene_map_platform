import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

import { loadLocalDevServerEnv } from './config/devServerEnv'

const localDevServerEnv = loadLocalDevServerEnv()

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '0.0.0.0',
    port: localDevServerEnv.frontendPort,
    proxy: {
      '/api': localDevServerEnv.backendProxyTarget,
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './tests/setup.ts',
  },
})
