import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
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

// X10.1 (docs/RBAC.md §10): an administrator makes a custom role with only the driving licence
// work and the default zone "Zone 1", gives it to a new user (the zone is pre-filled), and that
// user sees only those pages, no dashboard, and the 403 page at a Manufacturer URL.
// Runs as the e2e officer (a DSCC administrator). It ends by disabling the test user and removing
// its Keycloak user; the Django row and the custom role stay (assignments are history).

test('a custom role with driving pages and zone 1 controls what its user sees', async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const roleCode = `e2e_driving_${tag}`
  const roleName = `ড্রাইভিং ডেস্ক জোন-১ ${tag}`
  const email = `driving.${tag}@example.com`
  const newPassword = `Pw-${randomBytes(6).toString('hex')}-Aa1`
  let keycloakId = ''

  // 1) the role: a copy of the driving examiner without the dashboard, default zone Z1
  await page.goto('/officer/roles/new')
  await page.getByLabel(/^কোড/).fill(roleCode)
  await page.getByLabel('নাম (বাংলা)').fill(roleName)
  await page.getByLabel('নাম (ইংরেজি)').fill(`E2E driving desk ${tag}`)
  await page.getByLabel('বিদ্যমান রোল থেকে শুরু করুন').selectOption({ label: 'ড্রাইভিং পরীক্ষক' })
  const dashboard = page.getByRole('checkbox', { name: 'ড্যাশবোর্ড', exact: true })
  await expect(dashboard).toBeChecked()
  await dashboard.uncheck()
  await page.getByLabel('পূর্বনির্ধারিত জোন', { exact: true }).selectOption('OP_ZONE')
  await page.getByRole('checkbox', { name: 'বেগুনি অঞ্চল' }).check()
  await page.getByRole('button', { name: 'রোল তৈরি করুন' }).click()
  await expect(page).toHaveURL(/\/officer\/roles\/[0-9a-f-]{36}$/)
  await page.reload() // X10.1: what the server saved, not the form's own ticks
  const roleUrl = page.url()
  await expect(page.getByRole('heading', { name: roleName })).toBeVisible()
  await expect(page.getByLabel('পূর্বনির্ধারিত জোন', { exact: true })).toHaveValue('OP_ZONE')
  await expect(page.getByRole('checkbox', { name: 'ড্যাশবোর্ড', exact: true })).not.toBeChecked()

  // 2) the user: choosing the role pre-fills its zone
  await page.goto('/officer/users/new')
  await page.getByLabel('ইমেইল (লগইনে ব্যবহৃত)').fill(email)
  await page.getByLabel('পূর্ণ নাম (বাংলা)').fill('পরীক্ষামূলক ড্রাইভিং ডেস্ক')
  await page.getByRole('button', { name: 'রোল যোগ করুন' }).click()
  await page.getByLabel('রোল', { exact: true }).selectOption({ label: roleName })
  await expect(page.getByLabel('পরিসর')).toHaveValue('OP_ZONE')
  await expect(page.getByRole('checkbox', { name: 'বেগুনি অঞ্চল' })).toBeChecked()
  await page.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }).click()
  const dialog = page.getByRole('dialog')
  const temporary = (await dialog.getByTestId('temporary-password').innerText()).trim()
  await dialog.getByRole('button', { name: 'আমি লিখে নিয়েছি' }).click()
  await expect(page).toHaveURL(/\/officer\/users\/[0-9a-f-]{36}$/)
  await expect(page.getByText('বেগুনি অঞ্চল').first()).toBeVisible() // the zone on the profile
  const userUrl = page.url()
  keycloakId = await findKeycloakUserId(email)

  try {
    // 3) the user signs in: forced password change, then authenticator enrolment
    const ctx = await browser.newContext({
      baseURL: OFFICER_URL,
      storageState: { cookies: [], origins: [] },
    })
    const desk = await ctx.newPage()
    await desk.goto('/officer/')
    await desk.waitForURL(KEYCLOAK_PAGE)
    await desk.locator('input[name=username]').fill(email)
    await desk.locator('input[name=password]').fill(temporary)
    await desk.locator('#kc-login').click()
    for (let step = 0; step < 4 && !desk.url().startsWith(OFFICER_URL); step++) {
      await Promise.race([
        desk.waitForURL(OFFICER_APP),
        desk.locator('#password-new, #mode-manual').first().waitFor(),
      ]).catch(() => undefined)
      if (await desk.locator('#password-new').isVisible()) {
        await desk.locator('#password-new').fill(newPassword)
        await desk.locator('#password-confirm').fill(newPassword)
        await desk.locator('form#kc-passwd-update-form [type=submit]').click()
      } else if (await desk.locator('#mode-manual').isVisible()) {
        await desk.locator('#mode-manual').click()
        const secret = (await desk.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
        await desk.locator('#totp').fill(totp(secret))
        await desk.locator('#userLabel').fill('e2e')
        await desk.locator('#saveTOTPBtn').click()
      }
    }
    await desk.waitForURL(OFFICER_APP)

    // no dashboard: the home sends the user to their first allowed page
    await expect(desk).not.toHaveURL(/\/officer\/$/)
    const nav = await officerMenu(desk)
    await expect(nav.getByRole('link', { name: 'ড্রাইভিং পরীক্ষা' })).toBeVisible()
    await expect(nav.getByRole('link', { name: 'ড্যাশবোর্ড', exact: true })).toHaveCount(0)
    await expect(nav.getByRole('link', { name: 'ব্যবহারকারী' })).toHaveCount(0)
    await expect(nav.getByRole('link', { name: 'লাইসেন্স ও মডেল' })).toHaveCount(0)

    // a Manufacturer URL shows the 403 page; the API answers 403 as well
    await desk.goto('/officer/manufacturer/models')
    await expect(desk.getByText('অনুমতি নেই')).toBeVisible()
    expect(await apiStatus(desk, '/iam/users/')).toBe(403)
    expect(await apiStatus(desk, '/iam/me/')).toBe(200)

    await ctx.close()

    // leave the test account inert
    await page.goto(userUrl)
    await page.getByRole('button', { name: 'বন্ধ করুন' }).click()
    await page.getByRole('dialog').getByLabel('কারণ').fill('e2e cleanup')
    await page.getByRole('dialog').getByRole('button', { name: 'বন্ধ করুন' }).click()
    await expect(page.getByRole('button', { name: 'চালু করুন' })).toBeVisible()
    // and the role switched off (it was held, so it is deactivated, not deleted)
    await page.goto(roleUrl)
    await page.getByRole('button', { name: 'রোল নিষ্ক্রিয় করুন' }).click()
    await expect(page.getByRole('button', { name: 'রোল সক্রিয় করুন' })).toBeVisible()
  } finally {
    await deleteKeycloakUser(keycloakId)
  }
})
