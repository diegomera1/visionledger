import { defineConfig } from '@playwright/test'

const origin = 'http://127.0.0.1:6416'
export default defineConfig({
  testDir: './e2e',
  timeout: 40000,
  workers: 1,
  expect: { timeout: 8000 },
  reporter: 'list',
  use: {
    baseURL: origin,
    viewport: { width: 1440, height: 950 },
    locale: 'en-US',
    reducedMotion: 'reduce',
    screenshot: 'only-on-failure',
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
  },
  webServer: {
    command: 'uv run --frozen python scripts/serve.py --test',
    url: `${origin}/api/ready`,
    reuseExistingServer: false,
    gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
    timeout: 180_000,
    stdout: 'ignore',
    stderr: 'pipe',
  },
})
