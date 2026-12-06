import { expect, test } from '@playwright/test'
import { CITIZEN_URL, OFFICER_URL } from './helpers'

// W1.3: the citizen and the officer portal are two origins; each sends a browser that opens the
// other's address to the right place, and both reach the same API.
test.use({ storageState: { cookies: [], origins: [] } })

test('each root opens its own portal', async ({ request }) => {
  // H1: the citizen origin's root is now the **public homepage**, not a redirect to the citizen
  // portal. The officer origin still redirects to its own app.
  const c = await request.get(`${CITIZEN_URL}/`, { maxRedirects: 0 })
  expect(c.status()).toBe(200)
  expect(c.headers()['content-type']).toContain('text/html')
  // the public homepage, not the citizen portal
  expect(await c.text()).toContain('data-page="home"')
  const o = await request.get(`${OFFICER_URL}/`, { maxRedirects: 0 })
  expect(o.headers()['location']).toMatch(/\/officer\/$/)
})

test('the officer app on the citizen port, and the citizen app on the officer port, redirect across', async ({
  request,
}) => {
  const a = await request.get(`${CITIZEN_URL}/officer/users`, { maxRedirects: 0 })
  expect(a.headers()['location']).toBe(`${OFFICER_URL}/officer/users`)
  const b = await request.get(`${OFFICER_URL}/citizen/home`, { maxRedirects: 0 })
  expect(b.headers()['location']).toBe(`${CITIZEN_URL}/citizen/home`)
  const q = await request.get(`${CITIZEN_URL}/q/abc123`, { maxRedirects: 0 })
  expect(q.headers()['location']).toBe(`${OFFICER_URL}/q/abc123`)
})

test('both origins serve the API', async ({ request }) => {
  for (const base of [CITIZEN_URL, OFFICER_URL]) {
    expect((await request.get(`${base}/api/v1/health/live/`)).ok()).toBe(true)
  }
})

test("the homepage's CSP reaches the homepage only, never the portals", async ({ request }) => {
  // X9.1 H.4 (3): the homepage's Content-Security-Policy was set at the **server** level of the
  // citizen origin, so it also reached ``/citizen/*`` — the React SPA. The policy allows only
  // same-origin scripts, so it blocked the app's own inline script (Vite's React preamble) and
  // **the whole citizen portal rendered blank**. The officer origin never had the block, which
  // is why only the citizen portal broke.
  //
  // The policy belongs to the homepage: it is declared in ``homepage_headers.conf`` and included
  // in every homepage location.
  const home = await request.get(`${CITIZEN_URL}/`)
  expect(home.headers()['content-security-policy']).toContain("script-src 'self'")

  // the portals must not carry it
  for (const path of ['/citizen/home', '/citizen/receipt/anything']) {
    const res = await request.get(`${CITIZEN_URL}${path}`)
    expect(
      res.headers()['content-security-policy'],
      `${path} must not carry the homepage's CSP`,
    ).toBeUndefined()
  }
  // and the officer origin's own app never had one
  const officer = await request.get(`${OFFICER_URL}/officer/`)
  expect(officer.headers()['content-security-policy']).toBeUndefined()
})

test('the citizen portal renders (the CSP did not block its own script)', async ({ page }) => {
  // The blank page the CSP caused: the SPA's shell loaded, but React never started, so the
  // document stayed empty. This asserts the page is really there — the sign-in form the
  // protected route sends an anonymous visitor to.
  await page.goto(`${CITIZEN_URL}/citizen/home`)
  await expect(page.getByRole('heading')).toBeVisible({ timeout: 30_000 })
  await expect(page.locator('body')).not.toBeEmpty()
})
