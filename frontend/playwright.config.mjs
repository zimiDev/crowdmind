import { defineConfig, devices } from '@playwright/test'

// Every /api request is mocked in the tests (see e2e/mock.js). FLASK_PORT points
// the preview proxy at an unused port so nothing can reach a real backend.
export default defineConfig({
  testDir: './e2e',
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: 'list',
  timeout: 60000,
  expect: { timeout: 20000 },
  use: {
    ...devices['Desktop Chrome'],
    baseURL: 'http://127.0.0.1:4180',
    trace: 'retain-on-failure'
  },
  webServer: {
    command: 'npm run build && npx vite preview --host 127.0.0.1 --port 4180 --strictPort',
    url: 'http://127.0.0.1:4180',
    env: { FLASK_PORT: '4199' },
    reuseExistingServer: false,
    timeout: 180000
  }
})
