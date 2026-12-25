import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { CITIZEN_URL, OFFICER_URL } from './helpers'

// X18 §4.8: axe on every page of the officer menu and on the public pages, in each of the three
// UI styles (serious and critical violations fail), and a layout check at 360, 768, 1280 and 1920
// pixels (no horizontal scroll). The officer is the e2e officer, so the pages are those that role
// sees; the citizen pages that need a signed-in citizen are covered by the public ones here.

const STYLES = ['classic', 'poth', 'nothi']
const WIDTHS = [360, 768, 1280, 1920]
const PUBLIC = [`${OFFICER_URL}/`, `${CITIZEN_URL}/citizen/`]

type Hit = { rule: string; impact: string; page: string; style: string; target: string }

function withStyle(url: string, style: string): string {
  return url + (url.includes('?') ? '&' : '?') + `ui=${style}`
}

async function scan(page: Page, url: string, style: string, hits: Hit[]) {
  await page.goto(withStyle(url, style))
  await page.waitForLoadState('networkidle').catch(() => undefined)
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze()
  for (const v of result.violations) {
    if (v.impact !== 'serious' && v.impact !== 'critical') continue
    hits.push({
      rule: v.id,
      impact: v.impact,
      page: new URL(url, OFFICER_URL).pathname,
      style,
      target: `${String(v.nodes[0]?.target ?? '').slice(0, 60)} :: ${String(v.nodes[0]?.any[0]?.message ?? '').slice(0, 150)}`,
    })
  }
}

function summary(hits: Hit[]): string {
  const byRule = new Map<string, Hit[]>()
  for (const h of hits) byRule.set(h.rule, [...(byRule.get(h.rule) ?? []), h])
  return [...byRule.entries()]
    .map(([rule, list]) => {
      const pages = new Set(list.map((h) => `${h.style}:${h.page}`)).size
      const first = list[0]
      return `${rule} (${first?.impact}) on ${pages} page/style pairs, e.g. ${first?.page} [${first?.style}] ${first?.target}`
    })
    .join('\n')
}

test.describe.configure({ timeout: 900_000 })

for (const style of STYLES) {
  test(`officer and public pages have no serious or critical axe violation in the ${style} style`, async ({
    page,
  }) => {
    await page.goto('/officer/') // the browser starts signed in (global-setup)
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    await page.setViewportSize({ width: 1280, height: 900 })
    const hrefs = new Set<string>()
    for (const a of await page.locator('nav a[href^="/officer/"]').all()) {
      const h = await a.getAttribute('href')
      if (h && !h.includes('#')) hrefs.add(h)
    }
    expect(hrefs.size, 'the officer menu showed no links').toBeGreaterThan(5)
    const hits: Hit[] = []
    for (const path of hrefs) await scan(page, `${OFFICER_URL}${path}`, style, hits)
    for (const url of PUBLIC) await scan(page, url, style, hits)
    expect(hits, summary(hits)).toEqual([])
  })
}

// One test per width: each has its own time limit, so a busy computer does not fail all four.
for (const width of WIDTHS) {
  test(`no page scrolls sideways at ${width} pixels`, async ({ page }) => {
    await page.goto('/officer/') // the browser starts signed in (global-setup)
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    await page.setViewportSize({ width: 1280, height: 900 })
    const hrefs = new Set<string>()
    for (const a of await page.locator('nav a[href^="/officer/"]').all()) {
      const h = await a.getAttribute('href')
      if (h && !h.includes('#')) hrefs.add(h)
    }
    const wide: string[] = []
    await page.setViewportSize({ width, height: 900 })
    for (const path of [...hrefs].map((h) => `${OFFICER_URL}${h}`).concat(PUBLIC)) {
      await page.goto(path)
      await page.waitForLoadState('networkidle').catch(() => undefined)
      const over = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      if (over > 1) {
        const culprit = await page.evaluate(() => {
          const limit = document.documentElement.clientWidth
          let worst: Element | null = null
          let right = limit
          for (const el of document.body.querySelectorAll('*')) {
            const r = el.getBoundingClientRect()
            let clipped = false
            for (let up = el.parentElement; up && up !== document.body; up = up.parentElement) {
              if (getComputedStyle(up).overflowX !== 'visible') clipped = true
            }
            if (!clipped && r.width > 0 && r.right > right) {
              right = r.right
              worst = el
            }
          }
          const w = worst as HTMLElement | null
          return w ? `${w.tagName.toLowerCase()}.${String(w.className).slice(0, 70)}` : 'none'
        })
        wide.push(`${width}px ${new URL(path).pathname}: ${over}px too wide, widest: ${culprit}`)
      }
    }
    expect(wide, wide.join('\n')).toEqual([])
  })
}
