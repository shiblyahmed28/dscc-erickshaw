import { expect, test } from '@playwright/test'
import { CITIZEN_URL, NIDMOCK_URL, OFFICER_URL } from './helpers'

// X10.2: every address follows the ports in .env. `make e2e-ports` runs this with other ports.

test.use({ storageState: { cookies: [], origins: [] } })

test('the homepage links to the configured portals', async ({ page }) => {
  await page.goto(`${CITIZEN_URL}/pages/signin.html`)
  const choices = page.locator('#signin-choices')
  await expect(choices.locator(`a[href="${CITIZEN_URL}/citizen/"]`)).toBeVisible()
  await expect(choices.locator(`a[href="${OFFICER_URL}/officer/"]`)).toBeVisible()
})

test('the citizen origin sends officer pages and QR links to the officer port', async ({
  request,
}) => {
  for (const path of ['/officer/', '/field/', '/q/abc123']) {
    const answer = await request.get(`${CITIZEN_URL}${path}`, { maxRedirects: 0 })
    expect(answer.status()).toBe(302)
    expect(answer.headers()['location']).toBe(`${OFFICER_URL}${path}`)
  }
})

test('the old /nidmock path of both portals moved to the mock portal', async ({ request }) => {
  for (const origin of [CITIZEN_URL, OFFICER_URL]) {
    const answer = await request.get(`${origin}/nidmock/admin/`, { maxRedirects: 0 })
    expect(answer.status()).toBe(302)
    expect(answer.headers()['location']).toBe(`${NIDMOCK_URL}/admin/`)
  }
})

test('the mock NID portal asks for its own login at its root', async ({ page }) => {
  await page.goto(`${NIDMOCK_URL}/`)
  await expect(page).toHaveURL(new RegExp('/login/'))
  await expect(page.getByText('মক / Mock — ডেমো ব্যবহারের জন্য')).toBeVisible()
  await expect(page.locator('input[name=password]')).toBeVisible()
})
