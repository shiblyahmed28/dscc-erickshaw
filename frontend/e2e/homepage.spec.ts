import { expect, test } from '@playwright/test'
import { CITIZEN_URL } from './helpers'

// X10.8: the public homepage. It is served on the citizen origin (port 8080), at the root, and is
// drawn from the published content (GET /api/v1/public/homepage/). It is a **public** site: no
// sign-in, so every spec starts from a clean browser. (The editor's own flow is in
// homepage-editor.spec.ts.)

const HOME_URL = CITIZEN_URL

/** The DOM shapes this spec touches (the file is compiled with the Node library, no `dom`). */
interface BrowserDocument {
  documentElement: { scrollWidth: number; clientWidth: number }
  activeElement: { className?: string; closest(selector: string): unknown } | null
}

test.use({ storageState: { cookies: [], origins: [] } })

test.describe('the public homepage', () => {
  test('opens in Bangla with the four service cards', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)
    await expect(page.locator('html')).toHaveAttribute('lang', 'bn')
    await expect(page.locator('body')).toHaveAttribute('data-ready', 'true')

    const cards = page.locator('.svc-grid .svc')
    await expect(cards).toHaveCount(4)
    await expect(page.locator('.svc-grid')).toContainText('ই-রিকশা নিবন্ধন')
    await expect(page.locator('.svc-grid')).toContainText('চালক লাইসেন্স')
    await expect(page.locator('.svc-grid')).toContainText('প্রস্তুতকারক লাইসেন্স')
    await expect(page.locator('.svc-grid')).toContainText('গ্যারেজ')

    // the logo comes from the media library, with its alt text
    const logo = page.locator('#brand-logo')
    await expect(logo).toHaveAttribute('src', /public\/homepage\/media\//)
    await expect(logo).not.toHaveAttribute('alt', '')

    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    await expect(page.locator('footer.site')).toBeVisible()
  })

  test('body text is at least 17px and touch targets 48px', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)
    await expect(page.locator('body')).toHaveAttribute('data-ready', 'true')
    const size = await page.evaluate(() => {
      const g = globalThis as unknown as {
        document: { body: unknown }
        getComputedStyle(el: unknown): { fontSize: string }
      }
      return parseFloat(g.getComputedStyle(g.document.body).fontSize)
    })
    expect(size).toBeGreaterThanOrEqual(17)
    const box = await page.locator('.quick .btn').first().boundingBox()
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(48)
  })

  test('the English switch changes the page and is remembered', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)
    const cards = page.locator('.svc-grid .svc')
    await expect(cards).toHaveCount(4)

    await page.locator('#lang-switch button[data-lang="en"]').click()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
    await expect(page.locator('.svc-grid')).toContainText('E-rickshaw registration')
    // the switch redraws the cards, it does not add a second set
    await expect(cards).toHaveCount(4)

    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })

  test('the page still works when the storage is blocked', async ({ page }) => {
    await page.addInitScript(() => {
      const browser = globalThis as unknown as { localStorage: unknown }
      Object.defineProperty(browser, 'localStorage', {
        get() {
          throw new DOMException('The operation is insecure.', 'SecurityError')
        },
      })
    })
    await page.goto(`${HOME_URL}/`)
    await expect(page.locator('.svc-grid .svc')).toHaveCount(4)
    await page.locator('#lang-switch button[data-lang="en"]').click()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })

  test('a service page shows its steps, its fees from the fee table, and the apply link', async ({
    page,
  }) => {
    await page.goto(`${HOME_URL}/#/p/erickshaw`)
    await expect(page.locator('h1')).toContainText('ই-রিকশা নিবন্ধন')
    await expect(page.locator('.timeline li').first()).toBeVisible()
    // a fee shown beside a step comes from the fee table (taka, never typed text)
    await expect(page.locator('.step .pay').first()).toContainText('টাকা')
    const apply = page.locator('.pagehead').getByRole('link', { name: 'আবেদন শুরু করুন' })
    await expect(apply).toHaveAttribute('href', /citizen\/apply\?kind=erickshaw/)
  })

  test('the picture guide draws the phone screens', async ({ page }) => {
    await page.goto(`${HOME_URL}/#/p/guide`)
    await expect(page.locator('.mstep .phone')).toHaveCount(9)
    await expect(page.locator('.mstep .phone').first()).toBeVisible()
  })

  test('the fees, FAQ, contact and notices pages show their content', async ({ page }) => {
    await page.goto(`${HOME_URL}/#/p/fees`)
    await expect(page.locator('table.fee tbody tr').first()).toBeVisible()
    await expect(page.locator('table.fee').first()).toContainText('টাকা')
    // B-125: the fee cards stay in the page's column, two of the same width side by side
    const column = await page.locator('.pagehead .wrap').first().boundingBox()
    const feeCard = await page.locator('.feeboard-host .box').nth(0).boundingBox()
    const nextCard = await page.locator('.feeboard-host .box').nth(1).boundingBox()
    if (!column || !feeCard || !nextCard) throw new Error('the fee board is not drawn')
    expect(feeCard.x).toBeGreaterThanOrEqual(column.x)
    expect(nextCard.x + nextCard.width).toBeLessThanOrEqual(column.x + column.width)
    expect(Math.abs(feeCard.width - nextCard.width)).toBeLessThan(2)

    await page.goto(`${HOME_URL}/#/p/faq`)
    const first = page.locator('.faq details').first()
    await expect(first).not.toHaveAttribute('open', '')
    await first.locator('summary').click()
    await expect(first).toHaveAttribute('open', '')

    await page.goto(`${HOME_URL}/#/p/contact`)
    await expect(page.locator('main')).toContainText('নগর ভবন')

    await page.goto(`${HOME_URL}/#/p/notices`)
    await expect(page.locator('ul.notice li').first()).toBeVisible()
  })

  test('the status check answers with one neutral message when nothing matches', async ({
    page,
  }) => {
    await page.goto(`${HOME_URL}/#/p/status`)
    await page.locator('#an').fill('AP-0000-000000')
    await page.locator('#mn').fill('01700000000')
    await page.getByRole('button', { name: 'দেখুন' }).click()
    await expect(page.locator('#status-result')).toContainText('মিলছে না')
    // nothing about a person or a record in the answer
    await expect(page.locator('#status-result .trk')).toHaveCount(0)
  })

  test('an old /pages/ link goes to the new page', async ({ page }) => {
    await page.goto(`${HOME_URL}/pages/faq.html`)
    await expect(page).toHaveURL(/\/#\/p\/faq$/)
    await expect(page.locator('.faq details').first()).toBeVisible()
  })

  test('the sign-in page offers the citizen and the officer portal', async ({ page }) => {
    await page.goto(`${HOME_URL}/#/signin`)
    await expect(page.locator('main')).toContainText('নাগরিক')
    await expect(page.locator('main a[href*="officer"]')).toBeVisible()
    await expect(page.locator('main a[href*="citizen"]').first()).toBeVisible()
  })

  test('an unknown page says so and offers the way home', async ({ page }) => {
    await page.goto(`${HOME_URL}/#/p/does-not-exist`)
    await expect(page.locator('main h1')).toContainText('পাতাটি পাওয়া যায়নি')
    await expect(page.getByRole('link', { name: 'হোমে ফিরুন' })).toBeVisible()
  })

  test('the page shows a calm message and the hotline when the API is down', async ({ page }) => {
    await page.route('**/api/v1/public/homepage/**', (route) => route.abort())
    await page.goto(`${HOME_URL}/`)
    await expect(page.locator('main h1')).toContainText('দেখানো যাচ্ছে না')
    await expect(page.getByRole('button', { name: 'আবার চেষ্টা করুন' })).toBeVisible()
  })

  for (const hash of ['#/', '#/p/erickshaw', '#/p/fees', '#/p/status']) {
    test(`a phone of 360 px has no sideways scroll on ${hash}`, async ({ page }) => {
      await page.setViewportSize({ width: 360, height: 740 })
      await page.goto(`${HOME_URL}/${hash}`)
      await expect(page.locator('body')).toHaveAttribute('data-ready', 'true')
      await page.waitForLoadState('networkidle')
      const overflow = await page.evaluate(() => {
        const el = (globalThis as unknown as { document: BrowserDocument }).document.documentElement
        return el.scrollWidth - el.clientWidth
      })
      expect(overflow).toBeLessThanOrEqual(1)
    })
  }

  test('the keyboard reaches the skip link and the menu', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)
    await expect(page.locator('body')).toHaveAttribute('data-ready', 'true')
    await page.keyboard.press('Tab')
    const focused = await page.evaluate(() => {
      const doc = (globalThis as unknown as { document: BrowserDocument }).document
      return doc.activeElement?.className ?? ''
    })
    expect(focused).toContain('skip')

    let inMenu = false
    for (let step = 0; step < 12 && !inMenu; step += 1) {
      await page.keyboard.press('Tab')
      inMenu = await page.evaluate(() => {
        const doc = (globalThis as unknown as { document: BrowserDocument }).document
        return Boolean(doc.activeElement?.closest('nav.main'))
      })
    }
    expect(inMenu).toBe(true)
  })

  test('nothing is requested from a third-party host', async ({ page }) => {
    const outside: string[] = []
    page.on('request', (request) => {
      const url = new URL(request.url())
      const home = new URL(HOME_URL)
      if (url.protocol.startsWith('http') && url.host !== home.host) outside.push(request.url())
    })
    await page.goto(`${HOME_URL}/`)
    await page.locator('#lang-switch button[data-lang="en"]').click()
    await page.goto(`${HOME_URL}/#/p/erickshaw`)
    await page.waitForLoadState('networkidle')
    expect(outside).toEqual([])
  })
})

// X18-T9 (B-025, B-026): the rebuilt shell lost the footer heading colour and the widget's styles
test.describe('the public homepage styles', () => {
  test('footer headings are light on the dark footer and the help button floats', async ({
    page,
  }) => {
    await page.goto(`${HOME_URL}/?ui=classic`)
    await expect(page.locator('body')).toHaveAttribute('data-ready', 'true')
    const headings = page.locator('footer.site h2')
    await expect(headings.first()).toHaveCSS('color', 'rgb(255, 255, 255)')
    const button = page.locator('.assistant-button')
    await expect(button).toHaveCSS('position', 'fixed')
    await button.click()
    await expect(page.locator('.assistant-panel')).toHaveCSS('position', 'fixed')
  })
})

test('the scripts and styles are asked for again after an upgrade', async ({ request }) => {
  for (const file of ['css/site.css', 'css/poth.css', 'js/app.js']) {
    const answer = await request.get(`${HOME_URL}/${file}`)
    expect(answer.headers()['cache-control'], file).toBe('no-cache')
    expect(answer.headers()['etag'], file).toBeTruthy()
  }
})
