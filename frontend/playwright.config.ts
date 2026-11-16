import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests', fullyParallel: false, workers: 1, timeout: 90000,
  expect: { timeout: 15000 },
  use: {
    baseURL: process.env.UI_BASE_URL || 'http://127.0.0.1:5173',
    headless: true,
    channel: process.env.PLAYWRIGHT_CHANNEL || undefined,
    screenshot: 'only-on-failure', trace: 'retain-on-failure',
  },
  reporter: 'list',
  webServer: process.env.UI_BASE_URL ? undefined : {
    command: 'pnpm dev', url: 'http://127.0.0.1:5173', reuseExistingServer: !process.env.CI,
  },
});
