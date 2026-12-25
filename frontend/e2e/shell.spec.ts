import { expect, test, type Page } from '@playwright/test'
import { setServerPreferences, CITIZEN_URL, FULL_STYLE } from './helpers'

async function resetPrefs(page: Page) {
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  await setServerPreferences(page, { preferred_language: 'BN', preferred_theme: 'DSCC' })
  await page.evaluate(() => localStorage.clear())
}

test.describe('officer shell', () => {
  test.beforeEach(async ({ page }) => {
    await resetPrefs(page)
  })
  test.afterEach(async ({ page }) => {
    await resetPrefs(page)
  })

  test('renders the shell and switches language and theme, kept after reload', async ({ page }) => {
    await page.goto('/officer/')
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    await expect(page.getByRole('link', { name: 'ড্যাশবোর্ড', exact: true })).toBeVisible()
    // the colour skins belong to classic: City File and Path have no switch (ui-style.spec.ts)
    const skins = FULL_STYLE === 'classic'
    if (skins) await expect(page.locator('html')).toHaveAttribute('data-skin', 'dscc')

    await page.getByRole('radio', { name: 'EN' }).click()
    await expect(page.getByRole('link', { name: 'Dashboard', exact: true })).toBeVisible()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
    // the dashboard headline switches language too (P5.2 replaced the sample numbers)
    await expect(page.getByRole('heading', { level: 2 })).toContainText(
      skins ? 'e-rickshaws are legally eligible' : 'Good',
    )

    if (skins) {
      await page.getByRole('radio', { name: 'Dark' }).click()
      await expect(page.locator('html')).toHaveAttribute('data-skin', 'dark')
    }

    await page.reload()
    if (skins) await expect(page.locator('html')).toHaveAttribute('data-skin', 'dark')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
    await expect(page.getByRole('link', { name: 'Dashboard', exact: true })).toBeVisible()
  })

  test('deep link loads and unknown route shows the in-app 404', async ({ page }) => {
    await page.goto('/officer/applications')
    await expect(page.getByRole('heading', { name: 'আবেদনসমূহ', level: 1 })).toBeVisible()

    await page.goto('/officer/xyz')
    await expect(page.getByText('পাতাটি পাওয়া যায়নি')).toBeVisible()
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  })

  test('root redirects to the officer app', async ({ page }) => {
    await page.goto('/')
    await expect(page).toHaveURL(/\/officer\/$/)
  })
})

test.describe('other apps', () => {
  test('citizen layout', async ({ page }) => {
    await page.goto(`${CITIZEN_URL}/citizen/`)
    await expect(page.getByRole('heading', { name: 'নাগরিক পোর্টাল', level: 1 })).toBeVisible()
  })

  test('field layout', async ({ page }) => {
    await page.goto('/field/')
    await expect(page.getByRole('heading', { name: 'মাঠ যাচাই', level: 1 })).toBeVisible()
  })
})
