import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import {
  CITIZEN_PASSWORD,
  CITIZEN_URL,
  KEYCLOAK_PAGE,
  MAILPIT,
  signInWithPassword,
  toInternational,
} from './helpers'
import { ownerMobileOf, submitCounterApplication } from './workflow-helpers'

// W2.1: an application filed at the counter makes the owner's account. The owner gets a one-time
// link by SMS (mock: Mailpit), chooses a password, and later signs in by typing the 01… mobile.

/** The token of the set-password link sent to this mobile. */
async function linkToken(mobile: string): Promise<string> {
  const query = encodeURIComponent(`subject:"SMS to ${toInternational(mobile)}"`)
  for (let i = 0; i < 80; i++) {
    const list = (await (await fetch(`${MAILPIT}/api/v1/search?query=${query}`)).json()) as {
      messages: { ID: string }[]
    }
    for (const m of list.messages) {
      const full = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as {
        Text: string
      }
      const token = /set-password\?token=([\w-]+)/.exec(full.Text)?.[1]
      if (token) return token
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  throw new Error(`no set-password link arrived for ${mobile}`)
}

test('a counter-made account: the link sets a password, the 01… number signs in', async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const app = await submitCounterApplication(page, tag)
  const mobile = ownerMobileOf(app.id)
  expect(mobile).toMatch(/^01\d{9}$/)
  const token = await linkToken(mobile)

  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const citizen = await context.newPage()
  await citizen.goto(`${CITIZEN_URL}/citizen/set-password?token=${token}`)
  await citizen.getByLabel('পাসওয়ার্ড', { exact: true }).fill(CITIZEN_PASSWORD)
  await citizen.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(CITIZEN_PASSWORD)
  await citizen.getByRole('button', { name: 'পাসওয়ার্ড সংরক্ষণ করুন' }).click()
  await signInWithPassword(citizen, CITIZEN_PASSWORD)
  await context.close()

  // a fresh browser, no link: the owner types the number as it is written in Bangladesh
  const again = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const later = await again.newPage()
  await later.goto(`${CITIZEN_URL}/citizen/home`)
  await later.waitForURL(KEYCLOAK_PAGE)
  await signInWithPassword(later, CITIZEN_PASSWORD, mobile)
  await again.close()

  // the link worked once only
  const third = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const stale = await third.newPage()
  await stale.goto(`${CITIZEN_URL}/citizen/set-password?token=${token}`)
  await stale.getByLabel('পাসওয়ার্ড', { exact: true }).fill(CITIZEN_PASSWORD)
  await stale.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(CITIZEN_PASSWORD)
  await stale.getByRole('button', { name: 'পাসওয়ার্ড সংরক্ষণ করুন' }).click()
  await expect(stale.getByRole('alert')).toBeVisible()
  await third.close()
})
