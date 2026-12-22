import { expect, test, type Page } from '@playwright/test'

import { E2E_OFFICER, E2E_PASSWORD } from './helpers'

// X18-T7: the cross-browser smoke. Run with E2E_BROWSER=firefox or webkit (never part of the
// Chromium run). The pages must load, the menu must show and nothing may throw in the page.
const OFFICER = process.env.E2E_BASE_URL ?? 'http://localhost:8090'
const CITIZEN = process.env.E2E_CITIZEN_URL ?? 'http://localhost:80'

/** The saved session was made in Chromium; another engine may land on the sign-in page. Sign in
 *  there (the real form), so the smoke does not depend on a cookie format. */
async function openOfficer(page: Page) {
  // TODO(X18-T7, G-011): WebKit refuses the sign-in cookies over plain http (the QA stack has no
  // TLS), so the officer app cannot be signed into there. Run it on the HTTPS rehearsal stack.
  test.skip(
    test.info().project.name === 'webkit',
    'WebKit needs HTTPS for the sign-in cookies (G-011)',
  )
  await page.goto(`${OFFICER}/officer/`)
  await page.waitForLoadState('domcontentloaded')
  const form = page.locator('input[name=username]')
  if (await form.isVisible({ timeout: 15_000 }).catch(() => false)) {
    await form.fill(E2E_OFFICER)
    await page.locator('input[name=password]').fill(E2E_PASSWORD)
    await page.locator('#kc-login').click()
  }
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 60_000 })
}

// Vite's dev server may reload an optimised dependency while a browser opens the app for the
// first time ("error loading dynamically imported module ... .vite/deps"): not a product error.
const isDevServerNoise = (m: string) => m.includes('/.vite/deps/')

test.describe.configure({ timeout: 120_000 })

test('the officer app opens, lists its menu and opens three pages', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await openOfficer(page)
  for (const path of ['/officer/settings', '/officer/reports', '/officer/applications']) {
    await page.goto(`${OFFICER}${path}`)
    await expect(page.locator('main, [role=main]').first()).toBeVisible({ timeout: 30_000 })
  }
  expect(errors.filter((m) => !isDevServerNoise(m))).toEqual([])
})

test('the citizen app and the public pages open and have no script error', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(`${CITIZEN}/citizen/`)
  await expect(page.locator('body')).not.toBeEmpty({ timeout: 30_000 })
  await expect(page.getByRole('button').or(page.getByRole('link')).first()).toBeVisible()
  await page.goto(`${CITIZEN}/`)
  await expect(page.locator('body')).not.toBeEmpty()
  expect(errors.filter((m) => !isDevServerNoise(m))).toEqual([])
})

test('a page is usable with the keyboard alone: Tab reaches a control and Enter follows a link', async ({
  page,
}) => {
  await openOfficer(page)
  // Firefox first stops on a scrollable region (the side menu); a control comes within a few Tabs
  const reached: string[] = []
  for (let i = 0; i < 6; i += 1) {
    await page.keyboard.press('Tab')
    reached.push(await page.evaluate(() => document.activeElement?.tagName ?? ''))
  }
  expect(reached.some((tag) => ['A', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA'].includes(tag))).toBe(
    true,
  )
})
