import { createHmac, randomBytes } from 'node:crypto'
import { expect, type Locator, type Page } from '@playwright/test'

/** The look of this run: classic, or the style a full run sets for everybody
 * (`make e2e-style STYLE=… FULL=1`, X12.7). */
export const FULL_STYLE =
  process.env.E2E_FULL === '1' ? (process.env.E2E_STYLE ?? 'classic') : 'classic'

/** The button that approves a task: classic says "অনুমোদন", Path "অনুমোদন করে পাঠান", City File
 * "স্বাক্ষর করে পাঠান" (the decision panel is the same). */
export const APPROVE_BUTTON = /^(অনুমোদন|অনুমোদন করে পাঠান|স্বাক্ষর করে পাঠান)$/

/** The officer's whole menu. Classic and City File show it as a rail; Path keeps the pages of one
 * module in its sub-bar and the whole menu in the drawer of the ☰ button (below 820 px). */
export async function officerMenu(page: Page): Promise<Locator> {
  if (FULL_STYLE !== 'poth') return page.getByRole('navigation').first()
  await page.setViewportSize({ width: 800, height: 900 })
  await page.getByRole('button', { name: 'মেনু খুলুন' }).click()
  return page.getByRole('dialog').getByRole('navigation')
}

/** City File shows the sections of a file as folder tabs: open the tab when the page has one, and
 * wait for the `target` when it does not (classic and Path show it at once). */
export async function openFolderTab(page: Page, name: string, target: Locator): Promise<void> {
  const tab = page.getByRole('tab', { name, exact: true })
  await expect(tab.or(target).first()).toBeVisible({ timeout: 30_000 })
  if ((await tab.count()) > 0) await tab.click()
}

// X10.2: every address follows the ports in .env (Compose passes them in); the fallbacks are the
// default ports, for a run outside Compose.
export const MAILPIT = process.env.E2E_MAILPIT_URL ?? 'http://localhost:8025' // default port
/** The two portal origins (W1.3): officer (the default base URL) and citizen. */
export const OFFICER_URL = process.env.E2E_BASE_URL ?? 'http://localhost:8090' // default port
export const CITIZEN_URL = process.env.E2E_CITIZEN_URL ?? 'http://localhost:8080' // default port
export const KEYCLOAK_URL = process.env.E2E_KEYCLOAK_URL ?? 'http://localhost:8081' // default port
export const NIDMOCK_URL = process.env.E2E_NIDMOCK_URL ?? 'http://localhost:8030' // default port

const literal = (url: string) => url.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
/** For `waitForURL` / `toHaveURL`: any Keycloak page of the realm, its login page, the officer app. */
export const KEYCLOAK_PAGE = new RegExp(`^${literal(KEYCLOAK_URL)}/`)
export const KEYCLOAK_LOGIN = new RegExp(
  `^${literal(KEYCLOAK_URL)}/realms/dscc/protocol/openid-connect/auth`,
)
export const OFFICER_ORIGIN = new RegExp(`^${literal(OFFICER_URL)}`)
export const OFFICER_APP = new RegExp(`^${literal(OFFICER_URL)}/officer/`)
/** Either portal. */
export const PORTAL_ORIGINS = new RegExp(`^(${literal(OFFICER_URL)}|${literal(CITIZEN_URL)})/`)
/** Where download links point (MinIO's published API port). */
export const S3_ORIGIN = process.env.E2E_S3_URL ?? 'http://localhost:9002' // default port
export const E2E_OFFICER = 'e2e.officer@dscc.local'
/** The Police administrator of the tests: Police settings are not the DSCC's to change (rule 21). */
export const E2E_POLICE = 'e2e.police@dscc.local'
/** A second DSCC administrator, for steps that one person may not do alone (RD1.1). */
export const E2E_SECOND = 'e2e.second@dscc.local'
export const E2E_PASSWORD = process.env.DEV_SEED_PASSWORD ?? ''

/** Signs in through the real Keycloak page as the TOTP-exempt e2e officer. */
export async function loginAsOfficer(page: Page, path = '/officer/', username = E2E_OFFICER) {
  expect(E2E_PASSWORD, 'DEV_SEED_PASSWORD must be set (make seed-dev-users)').not.toBe('')
  await page.goto(path)
  await page.waitForURL(KEYCLOAK_LOGIN)
  await page.locator('input[name=username]').fill(username)
  await page.locator('input[name=password]').fill(E2E_PASSWORD)
  await page.locator('#kc-login').click()
  await page.waitForURL(OFFICER_APP)
  // the new frames have more than one navigation (X12.3)
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
}

/** Sets the server-side language/theme (what `/iam/me/preferences/` stores) via the page's own token. */
export async function setServerPreferences(
  page: Page,
  prefs: { preferred_language: 'BN' | 'EN'; preferred_theme: 'DSCC' | 'LIGHT' | 'DARK' },
) {
  await page.evaluate(async (body) => {
    const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
    const token = key
      ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string }).access_token
      : ''
    await fetch('/api/v1/iam/me/preferences/', {
      method: 'PATCH',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  }, prefs)
}

/** The Mailpit search for a contact: an email address gets mail, a mobile number gets the mock SMS
 * (an email with the subject "SMS to +880…"). */
function mailQuery(contact: string): string {
  return contact.includes('@') ? `to:${contact}` : `subject:"SMS to ${toInternational(contact)}"`
}

export function toInternational(mobile: string): string {
  return `+880${mobile.replace(/^\+?880|^0/, '')}`
}

/** The newest 6-digit code sent to a mobile number or email after `afterId` (Mailpit message id). */
export async function readCode(
  contact: string,
  afterId = '',
): Promise<{ code: string; subject: string; id: string }> {
  for (let i = 0; i < 40; i++) {
    const list = (await (
      await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(mailQuery(contact))}`)
    ).json()) as { messages: { ID: string; Subject: string }[] }
    const m = list.messages[0]
    if (m && m.ID !== afterId) {
      const full = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as {
        Text: string
      }
      const code = /\b(\d{6})\b/.exec(full.Text)?.[1]
      if (code) return { code, subject: m.Subject, id: m.ID }
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error(`no code arrived for ${contact}`)
}

/** The id of the newest message for a contact now (so the next `readCode` waits for a new one). */
export async function lastMessageId(contact: string): Promise<string> {
  const list = (await (
    await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(mailQuery(contact))}`)
  ).json()) as { messages: { ID: string }[] }
  return list.messages[0]?.ID ?? ''
}

// a fresh random password per run (12+ characters with upper, lower and a digit)
export const CITIZEN_PASSWORD = `Cz-${randomBytes(6).toString('hex')}-Aa1`

/** Why a public sign-up call was refused, as the message of the test failure. */
export function signupRefusal(name: string, status: number, code: string): string {
  if (status === 429)
    return `"${name}" answered 429: the sign-up limit, 60 an hour from one address (frontend/e2e/README.md)`
  if (code === 'OTP_RATE_LIMIT')
    return `"${name}" hit the one-time code limit (OTP_RATE_LIMIT): set OTP_MAX_PER_IP_PER_HOUR=200 in your local .env, restart the backend, or wait an hour (frontend/e2e/README.md)`
  return `"${name}" was refused with ${status} ${code} (frontend/e2e/README.md)`
}

/** Clicks a button that calls a public sign-up route and fails at once when the route refuses the
 * call (429 `SignupIPThrottle`, or a 4xx such as `OTP_RATE_LIMIT`), instead of waiting minutes
 * for a page that will not come. Only for steps that are expected to succeed. */
export async function clickSignupButton(page: Page, name: string) {
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/api/v1/public/citizen/') && r.request().method() === 'POST',
    ),
    page.getByRole('button', { name }).click(),
  ])
  if (response.status() >= 400) {
    const body = (await response.json().catch(() => ({}))) as { code?: string }
    throw new Error(signupRefusal(name, response.status(), body.code ?? ''))
  }
}

/** X8.2: the sign-up and reset pages ask how the code should arrive and start on SMS. Choose the
 * channel that fits the contact (an address cannot take an SMS and a number cannot take an e-mail).
 * Pages without the choice are left alone. */
export async function chooseCodeChannel(page: Page, contact: string) {
  const radio = page.getByRole('radio', { name: contact.includes('@') ? /^ইমেইল/ : /এসএমএস/ })
  if ((await radio.count()) > 0) await radio.check()
}

/** Signs a citizen up through the real pages (code by email or mock SMS), then signs in with the
 * password at Keycloak and waits for the citizen home. */
export async function registerCitizen(
  page: Page,
  contact: string,
  nameBn: string,
  opts: { nameEn?: string; password?: string } = {},
) {
  const password = opts.password ?? CITIZEN_PASSWORD
  await page.goto(`${CITIZEN_URL}/citizen/register`)
  await page.getByLabel(/মোবাইল নম্বর বা ইমেইল/).fill(contact)
  await page.getByLabel('নাম (বাংলায়)').fill(nameBn)
  if (opts.nameEn) await page.getByLabel(/নাম \(ইংরেজিতে\)/).fill(opts.nameEn)
  await chooseCodeChannel(page, contact)
  await clickSignupButton(page, 'কোড পাঠান')
  const { code } = await readCode(contact)
  await page.getByLabel('৬ সংখ্যার কোড').fill(code)
  await page.getByLabel('পাসওয়ার্ড', { exact: true }).fill(password)
  await page.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(password)
  await clickSignupButton(page, 'আমার অ্যাকাউন্ট খুলুন')
  await signInWithPassword(page, password)
}

/** On the Keycloak sign-in page: the username is prefilled (login hint); type the password. */
export async function signInWithPassword(page: Page, password: string, username?: string) {
  await page.waitForURL(KEYCLOAK_PAGE)
  if (username) await page.locator('input[name=username]').fill(username)
  await page.locator('input[name=password]').fill(password)
  await page.locator('#kc-login').click()
  await page.waitForURL(/\/citizen\/home/)
}

/** Reads the newest 6-digit code mailed to `email` from the Mailpit API. */
export async function readEmailedCode(email: string): Promise<{ code: string; subject: string }> {
  for (let i = 0; i < 40; i++) {
    const list = (await (
      await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${email}`)}`)
    ).json()) as {
      messages: { ID: string; Subject: string }[]
    }
    const m = list.messages[0]
    if (m) {
      const full = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as {
        Text: string
      }
      const code = /\b(\d{6})\b/.exec(full.Text)?.[1]
      if (code) return { code, subject: m.Subject }
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error(`no code email arrived for ${email}`)
}

// ---- throwaway Keycloak users (Admin API, backend-admin service account; dev only) ----
const KC = KEYCLOAK_URL

async function adminToken(): Promise<string> {
  const res = await fetch(`${KC}/realms/dscc/protocol/openid-connect/token`, {
    method: 'POST',
    body: new URLSearchParams({
      grant_type: 'client_credentials',
      client_id: 'backend-admin',
      client_secret: process.env.KEYCLOAK_ADMIN_CLIENT_SECRET ?? '',
    }),
  })
  const body = (await res.json()) as { access_token?: string }
  if (!body.access_token)
    throw new Error('cannot get a backend-admin token (KEYCLOAK_ADMIN_CLIENT_SECRET?)')
  return body.access_token
}

export async function createStaffUser(email: string, password: string, requiredActions: string[]) {
  const token = await adminToken()
  const res = await fetch(`${KC}/admin/realms/dscc/users`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: email,
      email,
      firstName: 'E2E',
      enabled: true,
      emailVerified: true,
      requiredActions,
      credentials: [{ type: 'password', value: password, temporary: false }],
    }),
  })
  if (res.status !== 201) throw new Error(`create user failed: ${res.status}`)
  return res.headers.get('Location')?.split('/').pop() ?? ''
}

export async function deleteKeycloakUser(userId: string) {
  if (!userId) return
  const token = await adminToken()
  await fetch(`${KC}/admin/realms/dscc/users/${userId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  })
}

/** RFC 6238 TOTP (SHA-1, 30 s, 6 digits) from the base32 secret Keycloak shows for manual entry. */
export function totp(base32Secret: string, at = Date.now()): string {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  let bits = ''
  for (const ch of base32Secret.replace(/[\s=]/g, '').toUpperCase())
    bits += alphabet.indexOf(ch).toString(2).padStart(5, '0')
  const key = Buffer.from(bits.match(/.{8}/g)?.map((b) => parseInt(b, 2)) ?? [])
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 1000 / 30)))
  const hmac = createHmac('sha1', key).update(counter).digest()
  const offset = (hmac[hmac.length - 1] ?? 0) & 0xf
  const code = (hmac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000
  return String(code).padStart(6, '0')
}

/** Keycloak id of a user by email (to clean up users created through the UI). */
export async function findKeycloakUserId(email: string): Promise<string> {
  const token = await adminToken()
  const res = await fetch(
    `${KC}/admin/realms/dscc/users?email=${encodeURIComponent(email)}&exact=true`,
    {
      headers: { Authorization: `Bearer ${token}` },
    },
  )
  const users = (await res.json()) as Array<{ id: string }>
  return users[0]?.id ?? ''
}

/** Status of an API call made with the page's own access token (the signed-in user's rights). */
export async function apiStatus(page: Page, path: string): Promise<number> {
  return page.evaluate(async (p) => {
    const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
    const token = key
      ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string }).access_token
      : ''
    const res = await fetch(`/api/v1${p}`, { headers: { Authorization: `Bearer ${token}` } })
    return res.status
  }, path)
}

/** JSON call to the API with the page's own access token (for setup and cleanup in specs). */
export async function apiJson(
  page: Page,
  method: string,
  path: string,
  body?: unknown,
): Promise<{ status: number; data: unknown }> {
  return page.evaluate(
    async ({ method, path, body }) => {
      const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
      const token = key
        ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string })
            .access_token
        : ''
      const res = await fetch(`/api/v1${path}`, {
        method,
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: body === undefined ? null : JSON.stringify(body),
      })
      return { status: res.status, data: res.status === 204 ? null : await res.json() }
    },
    { method, path, body },
  )
}

/** Picks the e2e area in the first address box on the page (R1.3): the ward fills by itself. */
export async function pickE2eArea(page: Page): Promise<void> {
  await page.getByPlaceholder('এলাকার নাম লিখুন').first().fill('E2E')
  await page.getByRole('option', { name: /ই-টু-ই পাড়া/ }).click()
  await expect(page.getByTestId('address-zone').first()).not.toHaveText('—')
}

/** A random tag written in Bangla letters and digits, for Bangla fields: since W5.3 the DSCC rule
 * ``INPUT_LANGUAGE`` = BN_ONLY refuses Latin letters there. */
export function banglaTag(text: string): string {
  const letters = 'কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষ'
  return [...text.toLowerCase()]
    .map((c) => (c >= 'a' && c <= 'z' ? letters.charAt(c.charCodeAt(0) - 97) : c))
    .join('')
}

/** Keycloak id of a user by **username** (a citizen who signed up by mobile has no e-mail there). */
export async function findKeycloakUserIdByUsername(username: string): Promise<string> {
  const token = await adminToken()
  const res = await fetch(
    `${KC}/admin/realms/dscc/users?username=${encodeURIComponent(username)}&exact=true`,
    { headers: { Authorization: `Bearer ${token}` } },
  )
  const users = (await res.json()) as Array<{ id: string }>
  return users[0]?.id ?? ''
}
