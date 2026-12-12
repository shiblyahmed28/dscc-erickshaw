import { expect, test } from '@playwright/test'
import { CITIZEN_URL } from './helpers'

// H1: the public homepage. It is served on the citizen origin (the port 8080), at the root.
//
// The homepage is a **public** site: it has no sign-in and no storage state, so every spec here
// starts from a clean browser.

/** The homepage's own origin (the citizen port), because the homepage replaces the old "/" redirect. */
const HOME_URL = CITIZEN_URL

/**
 * The parts of the DOM this spec touches. The file is compiled with the **Node** library (no
 * `dom`), like every other Playwright spec, so the DOM types are not in scope — the shapes below
 * say exactly what is used instead of pulling in the whole DOM library.
 */
interface BrowserDocument {
  documentElement: { scrollWidth: number; clientWidth: number }
  activeElement: { className?: string; closest(selector: string): unknown } | null
}

test.use({ storageState: { cookies: [], origins: [] } })

test.describe('the public homepage', () => {
  test('opens in Bangla with the five service cards', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)

    await expect(page).toHaveTitle(/ই-রিকশা সেবা পোর্টাল/)
    await expect(page.locator('html')).toHaveAttribute('lang', 'bn')

    // the city emblem in the header, loaded and named
    const logo = page.locator('img.brand-logo')
    await expect(logo).toHaveAttribute('alt', 'ঢাকা দক্ষিণ সিটি কর্পোরেশনের প্রতীক')
    await expect(logo).toHaveJSProperty('naturalWidth', 447)

    // four registration cards and the track card
    await expect(page.locator('#service-cards .card')).toHaveCount(5)
    await expect(page.locator('#service-cards')).toContainText('ই-রিকশা নিবন্ধন')
    await expect(page.locator('#service-cards')).toContainText('ই-রিকশা চালক লাইসেন্স')
    await expect(page.locator('#service-cards')).toContainText('প্রস্তুতকারক লাইসেন্স')
    await expect(page.locator('#service-cards')).toContainText('গ্যারেজ ও চার্জিং স্টেশন লাইসেন্স')
    await expect(page.locator('#service-cards')).toContainText('আবেদনের অবস্থা দেখুন')

    // the menu and the footer are there
    await expect(page.getByRole('navigation').first()).toBeVisible()
    await expect(page.locator('.footer')).toBeVisible()
  })

  test('the English switch changes the page and is remembered', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)

    const title = page.locator('html')
    await expect(title).toHaveAttribute('lang', 'bn')

    const cards = page.locator('#service-cards > li')
    const before = await cards.count()
    expect(before).toBeGreaterThan(0)

    await page.locator('#lang-switch').click()

    await expect(title).toHaveAttribute('lang', 'en')
    await expect(page).toHaveTitle(/E-Rickshaw Services Portal/)
    await expect(page.locator('#service-cards')).toContainText('E-Rickshaw registration')
    // X10.3 audit (block A5): the switch rebuilds the cards, it does not add a second set
    await expect(cards).toHaveCount(before)

    // the choice survives a reload
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })

  test('the page still works when the storage is blocked', async ({ page }) => {
    // a private window: localStorage throws, and the page must not break
    await page.addInitScript(() => {
      // `globalThis` instead of `window`: this file is compiled with the Node library (no DOM), so
      // the DOM names are not in scope here. Inside the browser they are the same object.
      const browser = globalThis as unknown as { localStorage: unknown }
      Object.defineProperty(browser, 'localStorage', {
        get() {
          throw new DOMException('The operation is insecure.', 'SecurityError')
        },
      })
    })
    await page.goto(`${HOME_URL}/`)

    await expect(page.locator('#service-cards .card')).toHaveCount(5)
    await page.locator('#lang-switch').click()
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })

  test('every registration card links to the citizen portal with its kind', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)

    const kinds: Array<[string, string]> = [
      ['ই-রিকশা নিবন্ধন', 'erickshaw'],
      ['ই-রিকশা চালক লাইসেন্স', 'driving'],
      ['প্রস্তুতকারক লাইসেন্স', 'manufacturer'],
      ['গ্যারেজ ও চার্জিং স্টেশন লাইসেন্স', 'garage'],
    ]
    for (const [title, kind] of kinds) {
      const card = page.locator('#service-cards .card', { hasText: title })
      const link = card.getByRole('link', { name: 'নতুন আবেদন' })
      await expect(link).toHaveAttribute('href', new RegExp(`kind=${kind}`))
      await expect(link).toHaveAttribute('href', /\/citizen\//)
    }
    // the track card opens the citizen's applications, not a new application
    const track = page.locator('#service-cards .card', { hasText: 'আবেদনের অবস্থা দেখুন' })
    await expect(track.getByRole('link').first()).toHaveAttribute(
      'href',
      /\/citizen\/applications$/,
    )
  })

  test('the sign-in page offers the citizen and the officer portal', async ({ page }) => {
    await page.goto(`${HOME_URL}/pages/signin.html`)

    await expect(page.locator('#signin-choices')).toContainText('নাগরিক লগইন')
    await expect(page.locator('#signin-choices')).toContainText('কর্মকর্তা লগইন')

    // the officer link is the configured one
    const officer = page.locator('#signin-choices a', { hasText: 'পোর্টালে যান' }).nth(1)
    await expect(officer).toHaveAttribute('href', /officer/)
  })

  test('the FAQ opens, and the contact and address pages show the values', async ({ page }) => {
    await page.goto(`${HOME_URL}/pages/faq.html`)

    const first = page.locator('.faq details').first()
    await expect(first).not.toHaveAttribute('open', '')
    await first.locator('summary').click()
    await expect(first).toHaveAttribute('open', '')
    await expect(page.locator('.faq details')).toHaveCount(12)

    await page.goto(`${HOME_URL}/pages/contact.html`)
    await expect(page.locator('#contact-details')).not.toBeEmpty()
    // the hotline and the office hours come from the content JSON, not from the markup
    await expect(page.locator('#contact-details')).toContainText('হটলাইন')
    await expect(page.locator('#contact-details')).toContainText('অফিসের সময়')

    await page.goto(`${HOME_URL}/pages/address.html`)
    // the address itself is in the content JSON
    await expect(page.locator('#address-details')).toContainText('নগর ভবন')
    await expect(page.locator('#address-details a')).toHaveAttribute('href', /openstreetmap\.org/)
  })

  test('the fees page shows the table', async ({ page }) => {
    await page.goto(`${HOME_URL}/pages/fees.html`)
    await expect(page.locator('table tbody tr')).toHaveCount(11)
  })

  test('an unknown path gives the 404 page', async ({ page }) => {
    const response = await page.goto(`${HOME_URL}/pages/does-not-exist.html`)
    expect(response?.status()).toBe(404)
    // the homepage's own page (not nginx's bare one), with the site header
    await expect(page.locator('body[data-page="notfound"]')).toBeVisible()
    await expect(page.locator('#site-header a').first()).toBeVisible()
  })

  test('a phone of 360 px has no sideways scroll', async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 })
    await page.goto(`${HOME_URL}/`)

    const overflow = await page.evaluate(() => {
      const el = (globalThis as unknown as { document: BrowserDocument }).document.documentElement
      return el.scrollWidth - el.clientWidth
    })
    expect(overflow).toBeLessThanOrEqual(1)
  })

  test('the keyboard reaches the skip link and the menu', async ({ page }) => {
    await page.goto(`${HOME_URL}/`)

    // the first tab stop is the skip link, so a keyboard user can jump to the content
    await page.keyboard.press('Tab')
    const focused = await page.evaluate(() => {
      const doc = (globalThis as unknown as { document: BrowserDocument }).document
      return doc.activeElement?.className ?? ''
    })
    expect(focused).toContain('skip-link')

    // the menu is reachable by tabbing on: the skip link, the help link, the language button and
    // then the menu's own links
    let inMenu = false
    for (let step = 0; step < 12 && !inMenu; step += 1) {
      await page.keyboard.press('Tab')
      inMenu = await page.evaluate(() => {
        const doc = (globalThis as unknown as { document: BrowserDocument }).document
        return Boolean(doc.activeElement?.closest('.menu'))
      })
    }
    expect(inMenu).toBe(true)
  })

  test('nothing is requested from a third-party host', async ({ page }) => {
    const outside: string[] = []
    page.on('request', (request) => {
      const url = new URL(request.url())
      const home = new URL(HOME_URL)
      if (url.host !== home.host) outside.push(request.url())
    })

    await page.goto(`${HOME_URL}/`)
    await page.locator('#lang-switch').click()
    await page.waitForLoadState('networkidle')

    expect(outside).toEqual([])
  })
})
