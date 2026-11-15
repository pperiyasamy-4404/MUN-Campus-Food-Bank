import { defineConfig } from '@playwright/test'

// Browser tests (review M2, 15 Nov): a real browser books, packs, hands over and
// closes a day on the demo, by itself. `npm run e2e` builds the pages first.
// They catch what the other tests can't see: a page that reloads the wrong thing,
// a button that's there but does nothing.
const PORT = 8002

export default defineConfig({
  testDir: './e2e',
  testMatch: '*.e2e.ts',
  // One demo for all of them: each test uses its own students and days.
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${PORT}`,
    viewport: { width: 390, height: 860 }, // a phone
    reducedMotion: 'reduce',
    // On a laptop, the Edge already installed. On GitHub, the Chromium the job installs.
    channel: process.env.CI ? undefined : 'msedge',
  },
  webServer: {
    command: 'node e2e/serve-demo.mjs',
    url: `http://localhost:${PORT}/api/pickup-days`,
    env: { DEMO_PORT: String(PORT) },
    reuseExistingServer: false,
    timeout: 120_000,
  },
})
