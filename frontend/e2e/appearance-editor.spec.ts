import { expect, test, type Page } from '@playwright/test'
import { loginAsOfficer, OFFICER_URL } from './helpers'

// X12.2: an administrator recolours the "poth" look, publishes it, and another browser session sees
// it; a low-contrast colour cannot be published. The look is put back at the end.

const BG = '#E8F0FF'
const hex = (page: Page) => page.getByRole('textbox', { name: /\(hex\)$/ })
const bgVariable = (page: Page) =>
  page.evaluate<string>(
    "getComputedStyle(document.documentElement).getPropertyValue('--bg').trim().toUpperCase()",
  )

async function openEditor(page: Page) {
  await page.goto('/officer/settings/appearance')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible({ timeout: 30_000 })
  await expect(hex(page).first()).toBeVisible()
}

test('recolour poth, publish, see it elsewhere, then put it back', async ({ page, browser }) => {
  test.setTimeout(180_000)
  try {
    await openEditor(page)
    const background = hex(page).nth(0)
    await background.fill(BG)
    // the live preview shows it at once
    await expect(page.getByTestId('theme-preview')).toHaveCSS(
      'background-color',
      'rgb(232, 240, 255)',
    )
    await page.getByRole('button', { name: 'প্রকাশ করুন' }).click()
    await expect(page.getByText('প্রকাশিত')).toBeVisible()

    // a second, separate session of the same officer: the published colour arrives with the page
    const other = await browser.newContext({
      baseURL: OFFICER_URL,
      storageState: { cookies: [], origins: [] },
    })
    const second = await other.newPage()
    await loginAsOfficer(second)
    await second.goto('/officer/?ui=poth')
    await expect(second.locator('html')).toHaveAttribute('data-ui', 'poth')
    await expect.poll(() => bgVariable(second)).toBe(BG)
    // classic is untouched
    await second.goto('/officer/?ui=classic')
    await expect.poll(() => bgVariable(second)).not.toBe(BG)
    await other.close()
  } finally {
    // back to the built-in look, published again, also when a step above failed
    await openEditor(page)
    await page.getByRole('button', { name: 'ডিফল্টে ফেরান' }).click()
    await page.getByRole('button', { name: 'প্রকাশ করুন' }).click()
    await expect(page.getByText('প্রকাশিত')).toBeVisible()
  }
  await page.goto('/officer/?ui=poth')
  await expect.poll(() => bgVariable(page)).toBe('#F4F3EF')
})

test('text that cannot be read cannot be published', async ({ page }) => {
  await openEditor(page)
  await hex(page).nth(2).fill('#F4F3EF') // the text colour equal to the page background
  await expect(page.getByRole('button', { name: 'প্রকাশ করুন' })).toBeDisabled()
  await expect(page.locator('[data-pair="ink-bg"]')).toHaveAttribute('data-ok', 'false')
  await page.getByRole('button', { name: 'ডিফল্টে ফেরান' }).click()
  await expect(page.getByRole('button', { name: 'প্রকাশ করুন' })).toBeEnabled()
})
