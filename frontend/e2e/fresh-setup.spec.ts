import { randomBytes, randomInt } from 'node:crypto'
import fs from 'node:fs'
import { expect, test, type Page } from '@playwright/test'
import {
  apiJson,
  CITIZEN_URL,
  KEYCLOAK_PAGE,
  OFFICER_APP,
  OFFICER_URL,
  pickE2eArea,
  registerCitizen,
  totp,
} from './helpers'

// The first day of a new installation (`make qa-fresh`): a database that holds the masters and
// nothing else. The super admin signs in for the first time, every page of the menu opens without
// data, the first staff account is made and used, and the first citizen reaches the form.
// Only on the empty QA stack, once per database: the first sign-in enrols the authenticator.

const EMPTY = { cookies: [], origins: [] }
// the menu's own list, so a new page is walked too (the file imports icons: read it as text)
const MENU = [
  ...new Set(
    [...fs.readFileSync('src/apps/officer/menu.ts', 'utf8').matchAll(/path: '([^':]+)'/g)].map(
      (m) => String(m[1]),
    ),
  ),
]

/** Sign in at Keycloak for the first time: a new password if asked, then the authenticator. */
async function firstSignIn(page: Page, email: string, password: string, newPassword: string) {
  await page.goto('/officer/')
  await page.waitForURL(KEYCLOAK_PAGE)
  await page.locator('input[name=username]').fill(email)
  await page.locator('input[name=password]').fill(password)
  await page.locator('#kc-login').click()
  for (let step = 0; step < 4 && !page.url().startsWith(OFFICER_URL); step++) {
    await Promise.race([
      page.waitForURL(OFFICER_APP),
      page.locator('#password-new, #mode-manual').first().waitFor(),
    ]).catch(() => undefined)
    if (await page.locator('#password-new').isVisible()) {
      await page.locator('#password-new').fill(newPassword)
      await page.locator('#password-confirm').fill(newPassword)
      await page.locator('form#kc-passwd-update-form [type=submit]').click()
    } else if (await page.locator('#mode-manual').isVisible()) {
      await page.locator('#mode-manual').click()
      const secret = (await page.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
      await page.locator('#totp').fill(totp(secret))
      await page.locator('#userLabel').fill('first day')
      await page.locator('#saveTOTPBtn').click()
    }
  }
  await page.waitForURL(OFFICER_APP)
  // the menu is empty until the user's rights have loaded; the first load of a new stack is slow
  await expect(page.getByRole('navigation').first().getByRole('link').first()).toBeVisible({
    timeout: 60_000,
  })
}

test('the super admin and the first officer of a new installation', async ({ browser }) => {
  test.setTimeout(900_000)
  const email = process.env.SUPER_ADMIN_EMAIL ?? ''
  const password = process.env.SUPER_ADMIN_PASSWORD ?? ''
  expect(email && password, 'run it with `make qa-fresh`').toBeTruthy()
  const tag = randomBytes(3).toString('hex')

  const ctx = await browser.newContext({ baseURL: OFFICER_URL, storageState: EMPTY })
  const admin = await ctx.newPage()
  const broken: string[] = []
  admin.on('response', (r) => {
    if (r.status() >= 500) broken.push(`${r.status()} ${new URL(r.url()).pathname}`)
  })
  admin.on('pageerror', (e) => broken.push(`${new URL(admin.url()).pathname}: ${e.message}`))

  await test.step('the super admin signs in for the first time', async () => {
    await firstSignIn(admin, email, password, `Pw-${randomBytes(6).toString('hex')}-Aa1`)
    const list = await apiJson(admin, 'GET', '/workflow/applications/')
    expect(list.status).toBe(200)
    expect((list.data as { count: number }).count, 'the database is not empty').toBe(0)
  })

  await test.step('every page of the menu opens without data', async () => {
    expect(MENU.length).toBeGreaterThan(40)
    for (const path of MENU) {
      await admin.goto(`/officer${path}`)
      await admin.waitForLoadState('networkidle').catch(() => undefined)
      await expect(admin.getByRole('heading').first(), path).toBeVisible()
      if ((await admin.locator('[data-slot="error-state"]').count()) > 0)
        broken.push(`${path}: ${await admin.locator('[data-slot="error-state"]').innerText()}`)
    }
    expect(broken).toEqual([])
  })

  await test.step('the first staff account is made and used', async () => {
    const officer = `first.${tag}@example.com`
    await admin.goto('/officer/users/new')
    await admin.getByLabel('ইমেইল (লগইনে ব্যবহৃত)').fill(officer)
    await admin.getByLabel('পূর্ণ নাম (বাংলা)').fill('প্রথম কর্মকর্তা')
    await admin.getByRole('button', { name: 'রোল যোগ করুন' }).click()
    await admin.getByLabel('রোল', { exact: true }).selectOption({ label: 'ড্রাইভিং পরীক্ষক' })
    await admin.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }).click()
    const dialog = admin.getByRole('dialog')
    const temporary = (await dialog.getByTestId('temporary-password').innerText()).trim()
    await dialog.getByRole('button', { name: 'আমি লিখে নিয়েছি' }).click()

    const desk = await browser.newContext({ baseURL: OFFICER_URL, storageState: EMPTY })
    const page = await desk.newPage()
    await firstSignIn(page, officer, temporary, `Pw-${randomBytes(6).toString('hex')}-Aa1`)
    await expect(page.locator('[data-slot="error-state"]')).toHaveCount(0)
    await desk.close()
  })

  expect(broken).toEqual([])
  await ctx.close()
})

test('the first citizen signs up, fills the profile and sees the form fee', async ({ browser }) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  const own = await browser.newContext({ baseURL: CITIZEN_URL, storageState: EMPTY })
  const page = await own.newPage()
  await registerCitizen(page, `citizen.${tag}@example.com`, 'প্রথম নাগরিক')

  // without a profile the page asks for it first
  await page.goto(`${CITIZEN_URL}/citizen/apply/erickshaw`)
  await expect(page.locator('a[href$="/citizen/profile"]').last()).toBeVisible()

  // the area is the one global-setup makes: a real installation loads its areas first
  await page.goto(`${CITIZEN_URL}/citizen/profile`)
  await page
    .getByLabel('এনআইডি নম্বর')
    .fill(`999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111'))
  await page.getByRole('button', { name: 'এগিয়ে যান' }).click()
  await page.getByLabel('নাম (বাংলা)').fill('প্রথম নাগরিক')
  await page.getByLabel('জন্ম তারিখ').fill('1988-04-12')
  await page.getByLabel('লিঙ্গ').selectOption('MALE')
  await pickE2eArea(page)
  await page.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()

  await expect(page).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })

  // the fee comes from the fee table: a new installation has it
  await page.goto(`${CITIZEN_URL}/citizen/apply/erickshaw`)
  await page.getByRole('button', { name: 'ফরম কিনতে এগিয়ে যান' }).click()
  await expect(page).toHaveURL(/\/citizen\/apply\/[0-9a-f-]{36}\/pay$/, { timeout: 30_000 })
  await expect(page.getByLabel('ফরমের ফি')).toContainText(/[১-৯][০-৯]/, { timeout: 30_000 })
  await expect(page.locator('[data-slot="error-state"]')).toHaveCount(0)
  await own.close()
})
