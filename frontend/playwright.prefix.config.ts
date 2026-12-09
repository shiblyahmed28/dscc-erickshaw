import { defineConfig, devices } from '@playwright/test'

// X10.6 (`make e2e-prefix`): only prefix.spec.ts, against the production rehearsal stack. Its
// certificate is self-signed; its domain is made up and mapped to this machine.
export default defineConfig({
  testDir: './e2e',
  testMatch: 'prefix.spec.ts',
  workers: 1,
  retries: 0,
  outputDir: process.env.PW_OUTPUT_DIR ?? 'test-results',
  reporter: [['list']],
  use: { ignoreHTTPSErrors: true, trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
