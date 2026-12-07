import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import {
  createStaffUser,
  deleteKeycloakUser,
  totp,
  KEYCLOAK_PAGE,
  OFFICER_ORIGIN,
  OFFICER_URL,
  OFFICER_APP,
} from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

test('staff must enrol TOTP at first login, then every login asks for the code', async ({
  browser,
}) => {
  test.setTimeout(120_000) // includes a deliberate wait for the next TOTP window
  const email = `totp.${randomBytes(4).toString('hex')}@dscc.local`
  const password = `Pw-${randomBytes(6).toString('hex')}-Aa1`
  const userId = await createStaffUser(email, password, ['CONFIGURE_TOTP'])
  const fresh = () => browser.newContext({ baseURL: OFFICER_URL })
  try {
    // 1) first login: password, then forced enrolment (QR / manual key)
    const ctx1 = await fresh()
    const page = await ctx1.newPage()
    await page.goto('/officer/')
    await page.waitForURL(KEYCLOAK_PAGE)
    await page.locator('input[name=username]').fill(email)
    await page.locator('input[name=password]').fill(password)
    await page.locator('#kc-login').click()

    await expect(page.locator('#kc-totp-secret-qr-code, img[alt]').first()).toBeVisible({
      timeout: 15000,
    })
    await page.locator('#mode-manual').click()
    const secret = (await page.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
    expect(secret.length).toBeGreaterThanOrEqual(16)
    await page.locator('#totp').fill(totp(secret))
    await page.locator('#userLabel').fill('e2e')
    await page.locator('#saveTOTPBtn').click()

    await page.waitForURL(OFFICER_APP)
    // a new account has no roles yet, so its menu is empty by design: the user name proves sign-in
    await expect(page.getByTestId('user-name')).not.toBeEmpty()
    await ctx1.close()

    // 2) a new browser session: password alone is not enough, the TOTP code is requested
    const ctx2 = await fresh()
    const page2 = await ctx2.newPage()
    await page2.goto('/officer/')
    await page2.waitForURL(KEYCLOAK_PAGE)
    await page2.locator('input[name=username]').fill(email)
    await page2.locator('input[name=password]').fill(password)
    await page2.locator('#kc-login').click()
    await expect(page2.locator('input[name=otp]')).toBeVisible({ timeout: 15000 })
    await expect(page2).not.toHaveURL(OFFICER_ORIGIN)
    // wait for the next 30 s window so the same code is not rejected as already used
    await page2.waitForTimeout(31_000)
    await page2.locator('input[name=otp]').fill(totp(secret))
    await page2.locator('#kc-login').click()
    await page2.waitForURL(OFFICER_APP)
    await ctx2.close()
  } finally {
    await deleteKeycloakUser(userId)
  }
})
