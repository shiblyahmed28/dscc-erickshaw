import { expect, test } from '@playwright/test'
import { apiJson, loginAsOfficer } from './helpers'

// R2.2: a plate's QR scanned by somebody who is not signed in. The printed link opens the officer
// sign-in, and after it the vehicle itself, not the dashboard.

test('a QR scanned while signed out opens the vehicle after sign-in', async ({ page, browser }) => {
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const list = (await apiJson(page, 'GET', '/fleet/registrations/?page_size=1')).data as {
    results: { id: string }[]
  }
  const first = list.results[0]
  expect(first, 'a registered vehicle exists').toBeTruthy()
  const reg = (await apiJson(page, 'GET', `/fleet/registrations/${first?.id}/`)).data as {
    qr_url: string
    vehicle_id: string
  }
  expect(reg.qr_url).toContain('/q/')

  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const scanner = await context.newPage()
  await loginAsOfficer(scanner, reg.qr_url)
  await expect(scanner).toHaveURL(new RegExp(`/vehicles/${reg.vehicle_id}`), { timeout: 30_000 })
  await context.close()
})
