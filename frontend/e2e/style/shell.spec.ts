import { expect, test, type Page } from '@playwright/test'

// X12.3: the officer's frame in nothi and poth at the four widths: no sideways scroll, the same
// menu reachable (the bar or rail on a wide screen, the ☰ drawer on a narrow one), and the command
// palette. Run with `make e2e-style STYLE=nothi` / `STYLE=poth`; classic has no new frame.

const STYLE = process.env.E2E_STYLE ?? 'classic'
const WIDTHS = [1440, 1024, 768, 360]
const NARROW = STYLE === 'poth' ? 820 : 900

const overflow = (page: Page) =>
  page.evaluate<number>(
    'document.documentElement.scrollWidth - document.documentElement.clientWidth',
  )

test.skip(STYLE === 'classic', 'classic keeps its own layout (covered by the whole suite)')

for (const width of WIDTHS) {
  test(`the officer frame at ${width}px: no sideways scroll, Applications reachable (${STYLE})`, async ({
    page,
  }) => {
    test.setTimeout(90_000)
    await page.setViewportSize({ width, height: 900 })
    await page.goto(`/officer/?ui=${STYLE}`)
    await expect(page.locator('html')).toHaveAttribute('data-ui', STYLE)
    await expect(page.locator('main')).toBeVisible({ timeout: 30_000 })
    expect(await overflow(page)).toBeLessThanOrEqual(1)

    if (width <= NARROW) {
      await page.getByRole('button', { name: 'মেনু খুলুন' }).click()
      const drawer = page.getByRole('dialog')
      await expect(drawer).toBeVisible()
      await drawer.getByRole('link', { name: 'আবেদনসমূহ' }).click()
    } else if (STYLE === 'poth') {
      await page.locator("[data-slot='module-tab']", { hasText: 'নিবন্ধন' }).first().click()
      await page.getByRole('link', { name: 'আবেদনসমূহ' }).first().click()
    } else {
      await page.getByRole('link', { name: 'আবেদনসমূহ' }).first().click()
    }
    await expect(page).toHaveURL(/\/officer\/applications$/)
    await expect(page.getByRole('heading', { name: 'আবেদনসমূহ', level: 1 }).first()).toBeVisible()
    expect(await overflow(page)).toBeLessThanOrEqual(1)
  })
}

test(`Ctrl+K finds a page by its name (${STYLE})`, async ({ page }) => {
  await page.goto(`/officer/?ui=${STYLE}`)
  await expect(page.locator('html')).toHaveAttribute('data-ui', STYLE)
  await expect(page.locator('main')).toBeVisible({ timeout: 30_000 })
  await page.keyboard.press('Control+k')
  const box = page.getByRole('combobox')
  await expect(box).toBeFocused()
  await box.fill('আবেদনসমূহ')
  await expect(page.getByRole('option', { name: /আবেদনসমূহ/ }).first()).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/officer\/applications$/)
})
