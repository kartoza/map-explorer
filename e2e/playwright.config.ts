import { defineConfig, devices } from '@playwright/test'

// E2E_CHROMIUM_PATH is for local runs where the bundled browser cannot be
// downloaded. CI leaves it unset and uses the browser Playwright installs.
const executablePath = process.env.E2E_CHROMIUM_PATH || undefined

export default defineConfig({
  testDir: './tests',
  timeout: 120_000,
  expect: { timeout: 30_000 },
  fullyParallel: false,
  workers: 1,
  // No retries: the suite is serial and its first test needs a stack with no public connection.
  retries: 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8000',
    trace: 'retain-on-failure',
    video: process.env.E2E_VIDEO ? 'on' : 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        launchOptions: {
          executablePath,
          // MapLibre needs WebGL, which headless Chromium only has through SwiftShader.
          args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
        },
      },
    },
  ],
})
