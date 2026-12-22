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
    ...(browser ? [] : ['browsers.spec.ts']),
    'docs/**',
    ...(style && !full ? [] : ['style/**']),
  ],
  globalSetup: './e2e/global-setup.ts',
  // One worker: every spec signs in as the same e2e officer, so they share one inbox, one bell,
  // one Keycloak session and the same dev database; in parallel they trip over each other (W0.1).
  fullyParallel: false,
  workers: 1,
  // One retry: the suite shares one dev stack (Keycloak, mail, DB), and a slow redirect or a
  // leftover task from an earlier spec can fail a spec once; a spec that fails twice is a real fault.
  retries: 1,
  // In Docker the output goes to /tmp so root-owned files never land in the bind-mounted source.
  outputDir: process.env.PW_OUTPUT_DIR ?? 'test-results',
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8090', // default port
    trace: 'retain-on-failure',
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
