import { expect, test, type Page, type Request } from '@playwright/test'
import { apiJson, loginAsOfficer, OFFICER_URL } from './helpers'

// X12.1: the three UI styles in the running app. The precedence table, the settings and the API are
// unit-tested; here: classic fetches none of the new fonts, ?ui= restyles, and a choice saved on
// the account shows in another browser.

const NEW_FONTS = /anek-bangla|noto-sans-bengali|archivo|tiro-bangla|ibm-plex-mono/i
const html = (page: Page) => page.locator('html')

function fontRequests(page: Page): string[] {
  const seen: string[] = []
  page.on('request', (request: Request) => {
    if (NEW_FONTS.test(request.url())) seen.push(request.url())
  })
  return seen
}

/** The saved choice of the e2e officer back to "none", whatever an earlier run left. */
async function followTheDefault(page: Page) {
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const saved = await apiJson(page, 'PATCH', '/iam/me/preferences/', { ui_style: '' })
  expect(saved.status).toBe(200)
  await page.evaluate(() => {
    localStorage.clear()
    sessionStorage.removeItem('dscc.ui.url')
  })
}

// X12.7: a full run in another style sets the default look and turns user switching off
// (infra/scripts/e2e-style-full.sh); these two specs test that very switching, so they run in the
// ordinary and the classic runs only.
test.skip(
  process.env.E2E_FULL === '1' && (process.env.E2E_STYLE ?? 'classic') !== 'classic',
  'the run fixes the look for everyone; the switching is tested in the ordinary run',
)

test.beforeEach(async ({ page }) => followTheDefault(page))
test.afterEach(async ({ page }) => followTheDefault(page))

test('classic downloads none of the new fonts; ?ui=poth restyles and loads them', async ({
  page,
}) => {
  const fonts = fontRequests(page)
  await page.goto('/officer/?ui=classic')
  await expect(page.getByRole('region', { name: 'মূল সংখ্যা' })).toBeVisible({ timeout: 30_000 })
  await expect(html(page)).toHaveAttribute('data-ui', 'classic')
  expect(fonts).toEqual([])

  await page.goto('/officer/?ui=poth')
  await expect(html(page)).toHaveAttribute('data-ui', 'poth')
  const heading = page.getByRole('heading', { level: 1 }).first()
  await expect(heading).toHaveCSS('font-family', /Anek Bangla/)
  await expect.poll(() => fonts.length).toBeGreaterThan(0)
  // the skins are classic's: no switch under another style
  await expect(page.getByRole('radio', { name: 'Dark' })).toHaveCount(0)

  // ?ui= stays for the tab while the officer moves around
  await page.goto('/officer/applications')
  await expect(html(page)).toHaveAttribute('data-ui', 'poth')
})

test('the look an officer chooses follows them to another browser', async ({ page, browser }) => {
  test.skip(process.env.E2E_FULL === '1', 'a full-style run switches the choice of look off')
  await page.getByRole('button', { name: 'চেহারা' }).click()
  await page.getByRole('radio', { name: 'নগর নথি' }).click()
  await expect(html(page)).toHaveAttribute('data-ui', 'nothi')

  const other = await browser.newContext({
    baseURL: OFFICER_URL,
    storageState: { cookies: [], origins: [] },
  })
  try {
    const second = await other.newPage()
    await loginAsOfficer(second)
    await expect(html(second)).toHaveAttribute('data-ui', 'nothi')
  } finally {
    await other.close()
  }
})
