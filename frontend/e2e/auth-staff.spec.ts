import { expect, test } from '@playwright/test'
import {
  E2E_OFFICER,
  loginAsOfficer,
  setServerPreferences,
  KEYCLOAK_PAGE,
  KEYCLOAK_LOGIN,
} from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

test('staff sign in (no TOTP for the e2e role), name shown, preferences persist, sign out', async ({
  page,
}) => {
  await loginAsOfficer(page)
  await setServerPreferences(page, { preferred_language: 'BN', preferred_theme: 'DSCC' })
  await page.reload()

  // Path shows an initial in a circle; its accessible name is the full name in every style
  await expect(page.getByTestId('user-name')).toHaveAccessibleName('E2E Officer')

  // language switch -> saved on the server (PATCH /iam/me/preferences/)
  const saved = page.waitForResponse(
    (r) => r.url().includes('/api/v1/iam/me/preferences/') && r.request().method() === 'PATCH',
  )
  await page.getByRole('radio', { name: 'EN' }).click()
  expect((await saved).status()).toBe(200)
  await expect(page.getByRole('link', { name: 'Dashboard', exact: true })).toBeVisible()

  // with the local choice wiped, the server preference alone restores English after a reload
  await page.evaluate(() => localStorage.clear())
  await page.reload()
  await expect(page.getByRole('link', { name: 'Dashboard', exact: true })).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')

  await setServerPreferences(page, { preferred_language: 'BN', preferred_theme: 'DSCC' }) // leave it clean

  // sign out ends the Keycloak session too
  await page.getByRole('button', { name: /Sign out|সাইন আউট/ }).click()
  await page.waitForURL(/\/officer\/signed-out/)
  await page.goto('/officer/')
  await page.waitForURL(KEYCLOAK_LOGIN)
  await expect(page.locator('input[name=password]')).toBeVisible()
  expect(E2E_OFFICER).toContain('@')
})

test('a wrong password shows the Keycloak error in Bangla', async ({ page }) => {
  await page.goto('/officer/')
  await page.waitForURL(KEYCLOAK_PAGE)
  await page.locator('input[name=username]').fill('nobody@dscc.local')
  await page.locator('input[name=password]').fill('definitely-wrong-password')
  await page.locator('#kc-login').click()
  await expect(page.getByText('ইমেইল বা পাসওয়ার্ড সঠিক নয়')).toBeVisible()
})
