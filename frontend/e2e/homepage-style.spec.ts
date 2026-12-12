import { expect, test } from '@playwright/test'
import { CITIZEN_URL } from './helpers'

// X12.6: the public homepage in each of the three styles. `?ui=` picks the style for this tab
// (js/ui.js adds css/poth.css or css/nothi.css); the pages, the words and the links stay the same.

test.use({ storageState: { cookies: [], origins: [] } })

interface BrowserDocument {
  documentElement: { scrollWidth: number; clientWidth: number }
}

const STYLES = ['classic', 'nothi', 'poth'] as const
let classicLinks: string[] = []

for (const ui of STYLES) {
  test(`the homepage in ${ui}: the same cards and links, no sideways scroll at 360 px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 360, height: 740 })
    await page.goto(`${CITIZEN_URL}/?ui=${ui}`)
    await expect(page.locator('html')).toHaveAttribute('data-ui', ui)
    await expect(page.locator('#service-cards .card')).toHaveCount(5)
    if (ui === 'classic') {
      await expect(page.locator('link[data-ui-css]')).toHaveCount(0)
    } else {
      await expect(page.locator(`link[data-ui-css][href$="css/${ui}.css"]`)).toHaveCount(1)
    }
    const hrefs = await page
      .locator('#service-cards a')
      .evaluateAll((els) => els.map((e) => e.getAttribute('href') ?? ''))
    expect(hrefs.length).toBeGreaterThan(4)
    if (ui === 'classic') classicLinks = hrefs
    else expect(hrefs).toEqual(classicLinks)

    const overflow = await page.evaluate(() => {
      const el = (globalThis as unknown as { document: BrowserDocument }).document.documentElement
      return el.scrollWidth - el.clientWidth
    })
    expect(overflow).toBeLessThanOrEqual(1)
    // the style is really applied: the hero is charcoal (poth), paper (nothi) or green (classic)
    const hero = await page.locator('.hero').evaluate(
      (e) =>
        (
          globalThis as unknown as {
            getComputedStyle(el: unknown): { backgroundColor: string }
          }
        ).getComputedStyle(e).backgroundColor,
    )
    const expected = { classic: null, nothi: 'rgb(251, 248, 240)', poth: 'rgb(18, 20, 24)' }[ui]
    if (expected) expect(hero).toBe(expected)
  })
}

test('the style chosen with ?ui= is kept while moving between pages of the tab', async ({
  page,
}) => {
  await page.goto(`${CITIZEN_URL}/?ui=poth`)
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
  await page.getByRole('link', { name: 'সেবাসমূহ' }).first().click()
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
})
