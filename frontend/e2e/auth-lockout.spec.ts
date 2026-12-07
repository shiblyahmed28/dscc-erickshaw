import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { createStaffUser, deleteKeycloakUser, KEYCLOAK_PAGE, PORTAL_ORIGINS } from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

for (const [lang, message] of [
  ['bn', 'বারবার ভুল চেষ্টার কারণে অ্যাকাউন্টটি সাময়িকভাবে বন্ধ'],
  ['en', 'temporarily locked after repeated failed attempts'],
] as const) {
  test(`five wrong passwords lock the account temporarily (${lang})`, async ({ page }) => {
    const email = `lock.${lang}.${randomBytes(4).toString('hex')}@dscc.local`
    const password = `Pw-${randomBytes(6).toString('hex')}-Aa1`
    const userId = await createStaffUser(email, password, [])
    try {
      await page.addInitScript((l) => localStorage.setItem('dscc.lang', l), lang)
      await page.goto('/officer/')
      await page.waitForURL(KEYCLOAK_PAGE)
      for (let i = 0; i < 5; i++) {
        await page.locator('input[name=username]').fill(email)
        await page.locator('input[name=password]').fill(`wrong-password-${i}`)
        await page.locator('#kc-login').click()
        await expect(page.locator('input[name=password]')).toBeVisible()
      }
      // even the correct password is refused now, with the lockout message
      await page.locator('input[name=username]').fill(email)
      await page.locator('input[name=password]').fill(password)
      await page.locator('#kc-login').click()
      await expect(page.getByText(message)).toBeVisible()
      await expect(page).not.toHaveURL(PORTAL_ORIGINS)
    } finally {
      await deleteKeycloakUser(userId)
    }
  })
}
