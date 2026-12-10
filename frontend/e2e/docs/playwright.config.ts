import { defineConfig, devices } from '@playwright/test'

// DOC1: the screenshots (`make docs-shots`, README.md here). Not part of `make e2e`: it runs only
// on the throwaway dscc-shots stack, without the e2e officer's global setup.
export default defineConfig({
  testDir: '.',
  testMatch: 'screens.spec.ts',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 180_000,
  expect: { timeout: 30_000 },
  outputDir: process.env.PW_OUTPUT_DIR ?? '/tmp/pw-docs-results',
  reporter: [['list']],
  // a missing control fails with its name instead of running into the test timeout
  use: { ...devices['Desktop Chrome'], actionTimeout: 30_000, navigationTimeout: 60_000 },
  projects: [{ name: 'docs-shots' }],
})
