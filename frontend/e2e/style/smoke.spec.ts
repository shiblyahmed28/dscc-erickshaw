import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { CITIZEN_URL, loginAsOfficer, registerCitizen } from '../helpers'

// X12: the smoke walk of one style (`make e2e-style STYLE=nothi`): sign-in, dashboard, a register,
// an application and the citizen's home, all with ?ui=STYLE. The same data and actions as classic.

const STYLE = process.env.E2E_STYLE ?? 'classic'

/** The style is on, nothing broke and the page does not scroll sideways. */
async function healthy(page: Page, errors: string[]) {
  await expect(page.locator('html')).toHaveAttribute('data-ui', STYLE)
  const overflow = await page.evaluate<number>(
    'document.documentElement.scrollWidth - document.documentElement.clientWidth',
  )
  expect(overflow).toBeLessThanOrEqual(1)
  expect(errors).toEqual([])
}

function pageErrors(page: Page): string[] {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  return errors
}

test.describe('officer', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test(`signs in, sees the dashboard, a register and an application (${STYLE})`, async ({
    page,
  }) => {
    test.setTimeout(120_000)
    const errors = pageErrors(page)
    await loginAsOfficer(page, `/officer/?ui=${STYLE}`)
    await expect(page.getByRole('region', { name: 'মূল সংখ্যা' })).toBeVisible({ timeout: 30_000 })
    await healthy(page, errors)

    await page.goto('/officer/applications')
    await expect(page.getByRole('heading', { name: 'আবেদনসমূহ', level: 1 })).toBeVisible()
    const first = page.getByRole('table').first().getByRole('link').first()
    await expect(first).toBeVisible({ timeout: 30_000 })
    await healthy(page, errors)

    await first.click()
    await expect(page).toHaveURL(/\/officer\/applications\/[0-9a-f-]{36}/)
    await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible({ timeout: 30_000 })
    await healthy(page, errors)
  })
})

test.describe('citizen', () => {
  // no officer SSO session: the citizen signs in at Keycloak
  test.use({ storageState: { cookies: [], origins: [] } })

  test(`a citizen signs up and sees the home page (${STYLE})`, async ({ page }) => {
    test.setTimeout(120_000)
    const errors = pageErrors(page)
    await page.goto(`${CITIZEN_URL}/citizen/?ui=${STYLE}`)
    await expect(page.locator('html')).toHaveAttribute('data-ui', STYLE)
    await registerCitizen(
      page,
      `citizen.${randomBytes(4).toString('hex')}@example.com`,
      'রহিম উদ্দিন',
    )
    // classic and nothi say "স্বাগতম"; Path greets by the time of day (X12.6)
    await expect(page.getByRole('heading', { name: /স্বাগতম|শুভ|রাত হয়েছে/ }).first()).toBeVisible()
    if (STYLE !== 'classic') await expect(page.locator('[data-slot="citizen-home"]')).toBeVisible()
    await healthy(page, errors)
    await page.setViewportSize({ width: 360, height: 780 })
    await healthy(page, errors)
    // on a phone the bell does not lie over the portal's name (X11, I-67)
    const name = await page.locator('header h1').evaluate((h1) => {
      const range = document.createRange()
      range.selectNodeContents(h1)
      const { left, right, top, bottom } = range.getBoundingClientRect()
      return { left, right, top, bottom }
    })
    for (const button of await page.locator('header button').all()) {
      const box = await button.boundingBox()
      if (!box) continue
      const apart =
        box.x >= name.right ||
        box.x + box.width <= name.left ||
        box.y >= name.bottom ||
        box.y + box.height <= name.top
      expect(apart, `"${await button.getAttribute('aria-label')}" covers the name`).toBe(true)
    }
  })
})
