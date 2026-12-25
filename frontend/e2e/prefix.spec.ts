/**
 * X10.6: the production build served under `https://<domain>/erickshaw/`, behind the VM's own nginx
 * file. Run by `make e2e-prefix` against the rehearsal stack (scripts/vm/rehearse.sh), never
 * against the dev stack.
 */
import { expect, test, type Page } from '@playwright/test'
import { totp } from './helpers'

const BASE = process.env.PREFIX_BASE ?? ''
const ORIGIN = BASE.replace(/\/erickshaw$/, '')
const under = (path: string) => `${BASE}${path}`

/** The token the app itself sends, taken from its first API call. */
async function bearer(page: Page, after: () => Promise<unknown>): Promise<string> {
  const sent = page.waitForRequest(
    (r) => r.url().startsWith(under('/api/v1/')) && !!r.headers()['authorization'],
  )
  await after()
  return (await sent).headers()['authorization'] ?? ''
}

async function password(page: Page, username: string, secret: string) {
  await page.waitForURL((url) => url.href.startsWith(under('/auth/')))
  await page.locator('input[name=username]').fill(username)
  await page.locator('input[name=password]').fill(secret)
  await page.locator('#kc-login').click()
}

test('the homepage and its links stay under the prefix', async ({ page }) => {
  const broken: string[] = []
  page.on('response', (r) => {
    if (r.status() >= 400) broken.push(`${r.status()} ${r.url()}`)
  })
  const doubled = page.locator('a[href*="erickshaw/erickshaw"]')
  await page.goto(under('/'))
  await expect(page.locator('a[href*="/erickshaw/citizen/"]').first()).toBeAttached()
  await expect(doubled).toHaveCount(0)
  // the officer portal is offered on the sign-in page
  await page.goto(under('/#/signin'))
  await expect(page.locator(`a[href="${under('/officer/')}"]`)).toBeVisible()
  await expect(page.locator(`a[href="${under('/citizen/')}"]`).first()).toBeVisible()
  await expect(doubled).toHaveCount(0)
  expect(broken).toEqual([])
})

test('the existing site is untouched and the admin pages are closed', async ({ request }) => {
  expect(await (await request.get(`${ORIGIN}/`)).text()).toBe('existing site')
  const health = await request.get(under('/api/v1/health/live/'))
  expect(health.status()).toBe(200)
  // the application's own HSTS must not bind the whole domain
  expect(health.headers()['strict-transport-security']).toBeUndefined()
  expect((await request.get(under('/auth/admin/'))).status()).toBe(403)
  expect((await request.get(under('/admin/'))).status()).toBe(404)
})

test('a plate QR link stays under the prefix', async ({ request }) => {
  const link = process.env.PREFIX_QR ?? ''
  expect(link.startsWith(under('/q/')), 'the demo sheet holds no prefixed QR link').toBe(true)
  const answer = await request.get(link, { maxRedirects: 0 })
  expect(answer.status()).toBe(302)
  const target = new URL(answer.headers()['location'] ?? '', link)
  expect(target.href).toBe(under(`/officer/q/${link.slice(under('/q/').length)}`))
})

test('a citizen signs in and downloads an invoice PDF', async ({ page, request }) => {
  const token = await bearer(page, async () => {
    await page.goto(under('/citizen/'))
    if (!page.url().startsWith(under('/auth/'))) {
      await page
        .getByRole('button', { name: /sign in|log in|সাইন ইন|লগইন|প্রবেশ/i })
        .first()
        .click()
    }
    await password(page, process.env.PREFIX_CITIZEN ?? '', process.env.PREFIX_PASSWORD ?? '')
    await page.waitForURL((url) => url.href.startsWith(under('/citizen/')))
  })
  const headers = { Authorization: token }
  const list = await (await request.get(under('/api/v1/citizen/invoices/'), { headers })).json()
  const invoice = (list.results ?? list)[0]
  expect(invoice, 'the demo owner has an invoice').toBeTruthy()
  const link = await (
    await request.get(under(`/api/v1/citizen/invoices/${invoice.id}/pdf/`), { headers })
  ).json()
  expect(link.url.startsWith(under('/')), link.url.split('?')[0]).toBe(true)
  const file = await request.get(link.url)
  expect(file.status()).toBe(200)
  expect((await file.body()).subarray(0, 4).toString()).toBe('%PDF')
})

test('an officer signs in with a password and an authenticator', async ({ page }) => {
  await page.goto(under('/officer/'))
  await password(page, 'admin@demo.example', process.env.PREFIX_ADMIN_PASSWORD ?? '')
  await page.locator('#mode-manual').click()
  const secret = (await page.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
  await page.locator('#totp').fill(totp(secret))
  await page.locator('#userLabel').fill('rehearsal')
  await page.locator('#saveTOTPBtn').click()
  await page.waitForURL((url) => url.href.startsWith(under('/officer/')))
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  // a reload of a deep link is answered by the app, still under the prefix
  await page.goto(under('/officer/vehicles'))
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
})

test('the links in a mail carry the prefix', async ({ page, request }) => {
  await page.goto(under('/officer/'))
  await page.waitForURL((url) => url.href.startsWith(under('/auth/')))
  await page.locator('a[href*="reset-credentials"]').click()
  await page.locator('input[name=username]').fill('demo.officer@demo.example')
  await page.locator('input[type=submit], button[type=submit]').first().click()
  const auth = `Basic ${Buffer.from(`dscc:${process.env.PREFIX_MAILPIT_PASSWORD}`).toString('base64')}`
  const mailbox = 'https://127.0.0.1:8443/mailpit/api/v1'
  await expect(async () => {
    const found = await (
      await request.get(`${mailbox}/search?query=to:demo.officer@demo.example`, {
        headers: { Authorization: auth },
      })
    ).json()
    const newest = found.messages?.[0]
    expect(newest).toBeTruthy()
    const mail = await (
      await request.get(`${mailbox}/message/${newest.ID}`, { headers: { Authorization: auth } })
    ).json()
    expect(`${mail.Text} ${mail.HTML}`).toContain(under('/auth/'))
  }).toPass({ timeout: 30_000 })
})
