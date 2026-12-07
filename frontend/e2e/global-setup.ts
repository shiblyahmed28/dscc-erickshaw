import { chromium, type FullConfig } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { OFFICER_URL, KEYCLOAK_PAGE, OFFICER_APP } from './helpers'

/**
 * Signs in once as the e2e officer through the real Keycloak page and stores the cookies
 * (the Keycloak SSO session). Specs that need a signed-in officer reuse them: the app then gets
 * its tokens through an instant SSO redirect instead of repeating the form.
 */
export default async function globalSetup(config: FullConfig) {
  const baseURL = config.projects[0]?.use.baseURL ?? OFFICER_URL
  const password = process.env.DEV_SEED_PASSWORD ?? ''
  if (!password) throw new Error('DEV_SEED_PASSWORD must be set (make seed-dev-users)')
  const out = process.env.E2E_AUTH_STATE ?? '/tmp/pw-auth/officer.json'
  fs.mkdirSync(path.dirname(out), { recursive: true })

  const browser = await chromium.launch()
  const page = await browser.newPage({ baseURL })
  await page.goto('/officer/')
  await page.waitForURL(KEYCLOAK_PAGE)
  await page.locator('input[name=username]').fill('e2e.officer@dscc.local')
  await page.locator('input[name=password]').fill(password)
  await page.locator('#kc-login').click()
  await page.waitForURL(OFFICER_APP)
  // R1.3: the address forms need one listed area; create it once through the API. The app gets its
  // token from an SSO redirect after the page URL is already /officer/: wait until it is stored.
  await page.waitForFunction(
    () => Object.keys(sessionStorage).some((k) => k.startsWith('oidc.user:')),
    undefined,
    { timeout: 30_000 },
  )
  await page.evaluate(async () => {
    const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
    const token = key
      ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string }).access_token
      : ''
    const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
    const search = await fetch('/api/v1/geo/areas/?q=E2E', { headers })
    if (!search.ok) throw new Error(`e2e area search failed: ${search.status}`)
    const found = (await search.json()) as { results?: unknown[] } | unknown[]
    if ((Array.isArray(found) ? found : (found.results ?? [])).length > 0) return
    const wards = (await (await fetch('/api/v1/geo/lookup/wards/', { headers })).json()) as {
      id: string
    }[]
    const made = await fetch('/api/v1/geo/areas/', {
      method: 'POST',
      headers,
      body: JSON.stringify({ ward_id: wards[0]?.id, name_en: 'E2E Para', name_bn: 'ই-টু-ই পাড়া' }),
    })
    if (!made.ok) throw new Error(`e2e area creation failed: ${made.status}`)
  })
  await page.context().storageState({ path: out })
  await browser.close()
}
