import { expect, test } from '@playwright/test'

test.use({ storageState: { cookies: [], origins: [] } })

test('opening the Officer Portal unauthenticated redirects to the Keycloak staff login', async ({
  page,
}) => {
  await page.goto('/officer/')
  await page.waitForURL(/localhost:8081\/realms\/dscc\/protocol\/openid-connect\/auth/)
  await expect(page.locator('input[name=username]')).toBeVisible()
  await expect(page.locator('input[name=password]')).toBeVisible() // staff flow: password (then TOTP)
})

test('the field app is protected too', async ({ page }) => {
  await page.goto('/field/')
  await page.waitForURL(/localhost:8081\/realms\/dscc\/protocol\/openid-connect\/auth/)
})

test('the citizen protected area redirects to the passwordless citizen login', async ({ page }) => {
  await page.goto('/citizen/home')
  await page.waitForURL(/localhost:8081\/realms\/dscc\/protocol\/openid-connect\/auth/)
  await expect(page.locator('input[name=username]')).toBeVisible()
  await expect(page.locator('input[name=password]')).toHaveCount(0)
})

test('the public pages stay public', async ({ page }) => {
  await page.goto('/citizen/')
  await expect(page.getByRole('heading', { name: 'নাগরিক পোর্টালে স্বাগতম' })).toBeVisible()
  await page.goto('/verify/abc')
  await expect(page.getByText('abc', { exact: true })).toBeVisible()
})
