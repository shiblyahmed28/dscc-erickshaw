import { expect, test } from '@playwright/test'
import { CITIZEN_URL } from './helpers'

// X12.6: the public homepage in each of the three styles. `?ui=` picks the style for this tab
// (js/ui.js adds css/poth.css or css/nothi.css); the pages, the words and the links stay the same.

test.use({ storageState: { cookies: [], origins: [] } })

interface BrowserDocument {
  documentElement: { scrollWidth: number; clientWidth: number }
}

const STYLES = ['classic', 'nothi', 'poth'] as const

interface Probe {
  getComputedStyle(el: unknown): { backgroundColor: string; color: string }
  createElement(tag: string): { style: { background: string }; remove(): void }
  body: { append(el: unknown): void }
}

/** What a token resolves to as a colour on this page (a probe element, so it is the same
 * `rgb(...)` text the browser gives for a computed colour). */
async function tokenColour(page: import('@playwright/test').Page, token: string) {
  return page.evaluate((name) => {
    const g = globalThis as unknown as { document: Probe } & Probe
    const el = g.document.createElement('i')
    el.style.background = `var(${name})`
    g.document.body.append(el)
    const colour = g.getComputedStyle(el).backgroundColor
    el.remove()
    return colour
  }, token)
}

/** WCAG contrast of the first menu link's text against the menu bar, whatever look is published. */
async function menuContrast(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const g = globalThis as unknown as {
      document: { querySelector(s: string): unknown }
      getComputedStyle(el: unknown): { backgroundColor: string; color: string }
    }
    const rgb = (c: string) => (c.match(/\d+(\.\d+)?/g) ?? []).slice(0, 3).map(Number)
    const lum = (c: string) => {
      const [r, gr, b] = rgb(c).map((v) => {
        const x = v / 255
        return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * (r ?? 0) + 0.7152 * (gr ?? 0) + 0.0722 * (b ?? 0)
    }
    const bar = g.getComputedStyle(g.document.querySelector('.menu'))
    const link = g.getComputedStyle(g.document.querySelector('.menu li:not(.menu-signin) a'))
    const [hi, lo] = [lum(bar.backgroundColor), lum(link.color)].sort((a, b) => b - a)
    return ((hi ?? 0) + 0.05) / ((lo ?? 0) + 0.05)
  })
}

for (const ui of STYLES) {
  test(`the homepage in ${ui}: the same cards and links, no sideways scroll at 360 px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 360, height: 740 })
    await page.goto(`${CITIZEN_URL}/?ui=classic`)
    await expect(page.locator('#service-cards .card')).toHaveCount(5)
    const classicLinks = await page
      .locator('#service-cards a')
      .evaluateAll((els) => els.map((e) => e.getAttribute('href') ?? ''))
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
    expect(hrefs).toEqual(classicLinks)

    const overflow = await page.evaluate(() => {
      const el = (globalThis as unknown as { document: BrowserDocument }).document.documentElement
      return el.scrollWidth - el.clientWidth
    })
    expect(overflow).toBeLessThanOrEqual(1)
    // the style is really applied. The look the administrator published (appearance.css) wins
    // over the homepage's own palette, so the expectation is the token as it resolves on this
    // page, not a fixed colour: the hero is paper (nothi, --surface) or charcoal (poth, --top)
    await page.waitForLoadState('networkidle')
    const hero = await page.locator('.hero').evaluate(
      (e) =>
        (
          globalThis as unknown as {
            getComputedStyle(el: unknown): { backgroundColor: string }
          }
        ).getComputedStyle(e).backgroundColor,
    )
    if (ui === 'nothi') expect(hero).toBe(await tokenColour(page, '--surface'))
    if (ui === 'poth') expect(hero).toBe(await tokenColour(page, '--top'))
    // and the bars stay readable under it (the published nothi bar is paper, not ink)
    if (ui !== 'classic') expect(await menuContrast(page)).toBeGreaterThanOrEqual(4.5)
  })
}

test('a published look wins over the homepage palette, and the bars stay readable', async ({
  page,
}) => {
  // a stub in place of the dev database's published looks: a light bar with dark text for poth
  await page.route('**/api/v1/public/appearance.css**', (route) =>
    route.fulfill({
      contentType: 'text/css',
      body: "html:root[data-ui='poth']{--top:#F2E8B0;--top-ink:#1A1A1A;--surface:#FFFFFF;}",
    }),
  )
  await page.goto(`${CITIZEN_URL}/?ui=poth`)
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
  await page.waitForLoadState('networkidle')
  const hero = await page
    .locator('.hero')
    .evaluate(
      (e) =>
        (
          globalThis as unknown as { getComputedStyle(el: unknown): { backgroundColor: string } }
        ).getComputedStyle(e).backgroundColor,
    )
  expect(hero).toBe('rgb(242, 232, 176)')
  expect(await menuContrast(page)).toBeGreaterThanOrEqual(4.5)
})

test('the style chosen with ?ui= is kept while moving between pages of the tab', async ({
  page,
}) => {
  await page.goto(`${CITIZEN_URL}/?ui=poth`)
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
  await page.getByRole('link', { name: 'সেবাসমূহ' }).first().click()
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
})
