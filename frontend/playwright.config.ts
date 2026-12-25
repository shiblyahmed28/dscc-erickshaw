import { defineConfig, devices } from '@playwright/test'

// X12.1: `make e2e-style STYLE=…` runs only the smoke walk of that style (e2e/style/)
const style = process.env.E2E_STYLE
// X12.7: with E2E_FULL=1 the whole suite runs, the style being the default look (infra/scripts/e2e-style-full.sh)
const full = process.env.E2E_FULL === '1'
const browser = ['firefox', 'webkit'].includes(process.env.E2E_BROWSER ?? '')
  ? (process.env.E2E_BROWSER as 'firefox' | 'webkit')
  : null

// E2E runs in the Playwright container (`make e2e`): Compose passes the origins from the ports in .env
// (E2E_BASE_URL = officer, E2E_CITIZEN_URL = citizen). The fallbacks are the default ports.
export default defineConfig({
  testDir: './e2e',
  // X10.6: runs only against the production rehearsal stack (playwright.prefix.config.ts)
  // DOC1's screenshots have their own config (e2e/docs/), for their own stack
  testIgnore: [
    'prefix.spec.ts',
    // only on an empty database (`make qa-fresh`)
    ...(process.env.E2E_FRESH === '1' ? [] : ['fresh-setup.spec.ts']),
    ...(browser ? [] : ['browsers.spec.ts']),
    'docs/**',
    ...(style && !full ? [] : ['style/**']),
  ],
  globalSetup: './e2e/global-setup.ts',
  // One worker: every spec signs in as the same e2e officer, so they share one inbox, one bell,
  // one Keycloak session and the same dev database; in parallel they trip over each other (W0.1).
  fullyParallel: false,
  workers: 1,
  // No retry (X11): a spec that passes only the second time hides a real race or a leftover.
  retries: 0,
  // In Docker the output goes to /tmp so root-owned files never land in the bind-mounted source.
  // X11: the dev server on a busy machine needs more than the built-in 5 s for a first load and 30 s
  // for a whole spec. What is checked stays the same; only a page that is slow gets time to finish.
  timeout: 90_000,
  expect: { timeout: 15_000 },
  outputDir: process.env.PW_OUTPUT_DIR ?? 'test-results',
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8090', // default port
    trace: 'retain-on-failure',
    // X11: a click or a fill that never finds its target fails here and names the step; without a
    // limit it waited for the whole test's time and only the clean-up after it was reported.
    actionTimeout: 60_000,
    // Keycloak SSO cookies of the e2e officer (written by global-setup); specs opt out with an empty state.
    storageState: process.env.E2E_AUTH_STATE ?? '/tmp/pw-auth/officer.json',
  },
  projects: [
    // X18-T7: the cross-browser smoke (`E2E_BROWSER=firefox|webkit`) runs only e2e/browsers.spec.ts
    ...(browser
      ? [
          {
            name: browser,
            testMatch: 'browsers.spec.ts',
            use: { ...devices[browser === 'firefox' ? 'Desktop Firefox' : 'Desktop Safari'] },
          },
        ]
      : []),
    ...(browser
      ? []
      : [
          style && !full
            ? {
                name: 'style',
                testMatch: 'style/**/*.spec.ts',
                use: { ...devices['Desktop Chrome'] },
              }
            : { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
        ]),
  ],
})
