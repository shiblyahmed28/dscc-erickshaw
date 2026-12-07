import { expect, test } from '@playwright/test'
import { CITIZEN_URL, KEYCLOAK_LOGIN } from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

test('opening the Officer Portal unauthenticated redirects to the Keycloak staff login', async ({
  page,
}) => {
  await page.goto('/officer/')
  await page.waitForURL(KEYCLOAK_LOGIN)
  await expect(page.locator('input[name=username]')).toBeVisible()
  await expect(page.locator('input[name=password]')).toBeVisible() // staff flow: password (then TOTP)
})

test('the field app is protected too', async ({ page }) => {
  await page.goto('/field/')
  await page.waitForURL(KEYCLOAK_LOGIN)
})

// W2.1 (ADR-W-016): citizens sign in with their email or mobile number and a password
test('the citizen protected area redirects to the citizen sign-in', async ({ page }) => {
  await page.goto(`${CITIZEN_URL}/citizen/home`)
  await page.waitForURL(KEYCLOAK_LOGIN)
  await expect(page.locator('input[name=username]')).toBeVisible()
  await expect(page.locator('input[name=password]')).toBeVisible()
})

test('the public pages stay public', async ({ page }) => {
  await page.goto(`${CITIZEN_URL}/citizen/`)
  await expect(page.getByRole('heading', { name: 'নাগরিক পোর্টালে স্বাগতম' })).toBeVisible()
})
