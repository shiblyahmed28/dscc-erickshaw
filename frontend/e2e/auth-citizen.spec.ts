import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { readEmailedCode, CITIZEN_URL } from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

test('citizen registers, gets an emailed code (Bangla subject), and lands on /citizen/home', async ({
  page,
}) => {
  const email = `citizen.${randomBytes(4).toString('hex')}@example.com`
  await page.goto(`${CITIZEN_URL}/citizen/`)
  await expect(page.getByRole('heading', { name: 'নাগরিক পোর্টালে স্বাগতম' })).toBeVisible()

  await page.getByRole('link', { name: 'নিবন্ধন করুন' }).click()
  await page.getByLabel('ইমেইল ঠিকানা').fill(email)
  await page.getByLabel('নাম (বাংলায়)').fill('রহিম উদ্দিন')
  await page.getByLabel('নাম (ইংরেজিতে)').fill('Rahim Uddin')
  await page.getByRole('button', { name: 'নিবন্ধন করে কোড নিন' }).click()

  // Keycloak: username form (email prefilled by login_hint), no password anywhere
  await page.waitForURL(/localhost:8081\/realms\/dscc/)
  await expect(page.locator('input[name=password]')).toHaveCount(0)
  await page.locator('#kc-login').click()

  await expect(page.locator('input[name=emailCode]')).toBeVisible({ timeout: 15000 })
  const { code, subject } = await readEmailedCode(email)
  expect(subject).toContain('লগইন কোড')
  await page.locator('input[name=emailCode]').fill(code)
  await page.locator('input[name=login]').click()

  await page.waitForURL(/localhost:8080\/citizen\/home/)
  await expect(
    page.getByRole('heading', { name: /স্বাগতম, Rahim Uddin|স্বাগতম, রহিম উদ্দিন/ }),
  ).toBeVisible()
})

test('registering the same address again reveals nothing new', async ({ page }) => {
  const email = `again.${randomBytes(4).toString('hex')}@example.com`
  for (let i = 0; i < 2; i++) {
    await page.goto(`${CITIZEN_URL}/citizen/register`)
    await page.getByLabel('ইমেইল ঠিকানা').fill(email)
    await page.getByLabel('নাম (বাংলায়)').fill('পুনরায়')
    await page.getByRole('button', { name: 'নিবন্ধন করে কোড নিন' }).click()
    await page.waitForURL(/localhost:8081\/realms\/dscc/) // same outcome both times
    await expect(page.locator('input[name=username]')).toHaveValue(email)
  }
})
