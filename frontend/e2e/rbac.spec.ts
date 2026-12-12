import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import {
  apiStatus,
  deleteKeycloakUser,
  findKeycloakUserId,
  totp,
  KEYCLOAK_PAGE,
  OFFICER_URL,
  OFFICER_APP,
  officerMenu,
} from './helpers'

// Journey E2 (docs/TESTING.md): an admin builds a role and a user; the user sees a restricted menu.
// Runs as the e2e officer (role `admin`) through the Keycloak SSO cookies from global-setup.
// It ends by disabling the test user and removing its Keycloak user; the Django row and the custom
// role stay in the dev database (assignments are history, never deleted).

test('admin creates a role and a user; the user sees only what the role allows', async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const roleCode = `e2e_clerk_${tag}` // X1.4: zone_clerk_* roles were removed
  const roleName = `জোন কেরানি ${tag}`
  const email = `clerk.${tag}@example.com`
  const newPassword = `Pw-${randomBytes(6).toString('hex')}-Aa1`
  let keycloakId = ''

  // 1) the role: a copy of "operator" without counter payments, plus the vehicles page
  await page.goto('/officer/roles/new')
  await page.getByLabel(/^কোড/).fill(roleCode)
  await page.getByLabel('নাম (বাংলা)').fill(roleName)
  await page.getByLabel('নাম (ইংরেজি)').fill(`E2E clerk ${tag}`)
  await page.getByLabel('বিদ্যমান রোল থেকে শুরু করুন').selectOption({ label: 'ডেটা এন্ট্রি অপারেটর' })
  const payment = page.getByRole('checkbox', { name: 'কাউন্টারে পরিশোধ গ্রহণ' })
  await expect(payment).toBeChecked() // copied from operator
  await payment.uncheck()
  await page.getByRole('checkbox', { name: 'ই-রিকশা প্রোফাইল' }).check()
  await page.getByRole('button', { name: 'রোল তৈরি করুন' }).click()
  await expect(page).toHaveURL(/\/officer\/roles\/[0-9a-f-]{36}$/)
  await page.reload() // X10.1: what the server saved, not the form's own ticks
  await expect(page.getByRole('heading', { name: roleName })).toBeVisible()
  await expect(page.getByRole('checkbox', { name: 'কাউন্টারে পরিশোধ গ্রহণ' })).not.toBeChecked()
  await expect(page.getByRole('checkbox', { name: 'ই-রিকশা প্রোফাইল' })).toBeChecked()

  // 2) the user, scoped to the head office; the temporary password is shown once
  await page.goto('/officer/users/new')
  await page.getByLabel('ইমেইল (লগইনে ব্যবহৃত)').fill(email)
  await page.getByLabel('পূর্ণ নাম (বাংলা)').fill('পরীক্ষামূলক কেরানি')
  await page.getByRole('button', { name: 'রোল যোগ করুন' }).click()
  await page.getByLabel('রোল', { exact: true }).selectOption({ label: roleName })
  await page.getByLabel('পরিসর').selectOption('OFFICE')
  await page.getByRole('checkbox', { name: 'নগর ভবন' }).check()
  await page.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }).click()
  const dialog = page.getByRole('dialog')
  const temporary = (await dialog.getByTestId('temporary-password').innerText()).trim()
  expect(temporary).toHaveLength(16)
  await dialog.getByRole('button', { name: 'আমি লিখে নিয়েছি' }).click()
  await expect(page).toHaveURL(/\/officer\/users\/[0-9a-f-]{36}$/)
  await expect(page.getByText(temporary)).toHaveCount(0) // shown once only
  const userUrl = page.url()
  keycloakId = await findKeycloakUserId(email)

  try {
    // 3) the new user signs in: forced password change, then authenticator enrolment
    const ctx = await browser.newContext({
      baseURL: OFFICER_URL,
      storageState: { cookies: [], origins: [] },
    })
    const clerk = await ctx.newPage()
    await clerk.goto('/officer/')
    await clerk.waitForURL(KEYCLOAK_PAGE)
    await clerk.locator('input[name=username]').fill(email)
    await clerk.locator('input[name=password]').fill(temporary)
    await clerk.locator('#kc-login').click()
    // Keycloak asks for the required actions in its own order: handle whichever page comes
    for (let step = 0; step < 4 && !clerk.url().startsWith(OFFICER_URL); step++) {
      await Promise.race([
        clerk.waitForURL(OFFICER_APP),
        clerk.locator('#password-new, #mode-manual').first().waitFor(),
      ]).catch(() => undefined)
      if (await clerk.locator('#password-new').isVisible()) {
        await clerk.locator('#password-new').fill(newPassword)
        await clerk.locator('#password-confirm').fill(newPassword)
        await clerk.locator('form#kc-passwd-update-form [type=submit]').click()
      } else if (await clerk.locator('#mode-manual').isVisible()) {
        await clerk.locator('#mode-manual').click()
        const secret = (await clerk.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
        await clerk.locator('#totp').fill(totp(secret))
        await clerk.locator('#userLabel').fill('e2e')
        await clerk.locator('#saveTOTPBtn').click()
      }
    }
    await clerk.waitForURL(OFFICER_APP)

    // only the permitted menu entries, nothing administrative
    const nav = await officerMenu(clerk)
    await expect(nav.getByRole('link', { name: 'ই-রিকশা প্রোফাইল' })).toBeVisible()
    await expect(nav.getByRole('link', { name: 'আবেদনসমূহ' })).toBeVisible()
    await expect(nav.getByRole('link', { name: 'ব্যবহারকারী' })).toHaveCount(0)
    await expect(nav.getByRole('link', { name: 'রোল ও অনুমতি' })).toHaveCount(0)
    await expect(nav.getByRole('link', { name: 'অডিট লগ' })).toHaveCount(0)

    // a forbidden URL shows the 403 page; the API answers 403 as well
    await clerk.goto('/officer/users')
    await expect(clerk.getByText('অনুমতি নেই')).toBeVisible()
    expect(await apiStatus(clerk, '/iam/users/')).toBe(403)
    expect(await apiStatus(clerk, '/iam/me/')).toBe(200)

    // 4) disabling blocks the very next API call; enabling restores it
    await page.goto(userUrl)
    await page.getByRole('button', { name: 'বন্ধ করুন' }).click()
    await page.getByRole('dialog').getByLabel('কারণ').fill('e2e পরীক্ষা')
    await page.getByRole('dialog').getByRole('button', { name: 'বন্ধ করুন' }).click()
    await expect(page.getByRole('button', { name: 'চালু করুন' })).toBeVisible()
    expect(await apiStatus(clerk, '/iam/me/')).toBe(403)
    await page.getByRole('button', { name: 'চালু করুন' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'চালু করুন' }).click()
    await expect(page.getByRole('button', { name: 'বন্ধ করুন' })).toBeVisible()
    expect(await apiStatus(clerk, '/iam/me/')).toBe(200)

    // 5) the designated super administrator cannot be disabled (ADR-W-025; Bangla message)
    await disableUser(page, 'admin@dscc.local')
    await expect(
      page.getByRole('alert').filter({ hasText: 'নির্ধারিত সুপার অ্যাডমিন অ্যাকাউন্ট' }),
    ).toBeVisible()

    // 6) everything above is in the audit log, and the logins in the login history
    await page.goto('/officer/admin/audit')
    await page.getByLabel('বিষয় (যেমন core.file)').fill('iam.role')
    await page.getByRole('button', { name: 'খুঁজুন' }).click()
    await expect(
      page.getByRole('table', { name: 'অডিট লগ' }).getByText('iam.role').first(),
    ).toBeVisible()
    await page.getByLabel('বিষয় (যেমন core.file)').fill('iam.user')
    await page.getByRole('button', { name: 'খুঁজুন' }).click()
    await expect(
      page.getByRole('table', { name: 'অডিট লগ' }).getByText('iam.user').first(),
    ).toBeVisible()
    await page.goto('/officer/login-events')
    await expect(page.getByRole('table', { name: 'লগইন ইতিহাস' })).toBeVisible()
    // leave the test account inert: disabled (its Keycloak user is deleted below)
    await page.goto(userUrl)
    await page.getByRole('button', { name: 'বন্ধ করুন' }).click()
    await page.getByRole('dialog').getByLabel('কারণ').fill('e2e cleanup')
    await page.getByRole('dialog').getByRole('button', { name: 'বন্ধ করুন' }).click()
    await expect(page.getByRole('button', { name: 'চালু করুন' })).toBeVisible()
    await ctx.close()
  } finally {
    await deleteKeycloakUser(keycloakId)
  }
})

async function disableUser(page: Page, email: string) {
  await page.goto('/officer/users')
  await page.getByLabel('নাম, ইমেইল বা পদ খুঁজুন').fill(email)
  await page.getByRole('button', { name: 'খুঁজুন' }).click()
  await page
    .getByRole('link', { name: /.+/ })
    .filter({ hasText: /DSCC Admin|Admin|admin/ })
    .first()
    .click()
  await page.getByRole('button', { name: 'বন্ধ করুন' }).click()
  await page.getByRole('dialog').getByLabel('কারণ').fill('e2e পরীক্ষা')
  await page.getByRole('dialog').getByRole('button', { name: 'বন্ধ করুন' }).click()
}
