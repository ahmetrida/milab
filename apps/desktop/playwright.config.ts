import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests/ui',
  retries: 0,
  workers: 1,
  timeout: 60000,
  expect: { timeout: 7500 },
  reporter: 'list',
  use: {
    viewport: { width: 1440, height: 900 },
    contextOptions: { reducedMotion: 'reduce' },
    screenshot: 'only-on-failure',
    launchOptions: { executablePath: process.env.CHROMIUM_BIN || undefined }
  }
})
