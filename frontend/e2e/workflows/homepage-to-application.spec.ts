import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import {
  banglaTag,
  CITIZEN_PASSWORD,
  CITIZEN_URL,
  deleteKeycloakUser,
  findKeycloakUserId,
  KEYCLOAK_PAGE,
  registerCitizen,
} from '../helpers'

// X10.3 workflow 13: the public homepage → a registration card → the sign-in → the right
// application. A citizen who is signed out presses a card's "নতুন আবেদন": the portal sends them to
// sign in and brings them back to that kind of application, not to the home page. A licence card
// only marks its card (starting a licence makes a record and an invoice, so a link never does);
// the e-rickshaw card goes straight to the registration form.

const EMPTY = { cookies: [], origins: [] }

test('a homepage card leads through the sign-in to the right application', async ({ browser }) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const email = `home.${tag}@example.com`

  // ---- a citizen with an account (made in a browser of its own)
  const signup = await browser.newContext({ storageState: EMPTY })
  await registerCitizen(await signup.newPage(), email, `পরীক্ষা নাগরিক ${banglaTag(tag)}`)
  await signup.close()

  const context = await browser.newContext({ storageState: EMPTY })
  try {
    const page = await context.newPage()

    // ---- signed out, on the homepage: the garage card
    await page.goto(`${CITIZEN_URL}/`)
    const garage = page.locator('#service-cards .card', {
      hasText: 'গ্যারেজ ও চার্জিং স্টেশন লাইসেন্স',
    })
    await garage.getByRole('link', { name: 'নতুন আবেদন' }).click()

    // ---- the portal asks the citizen to sign in
    await page.waitForURL(KEYCLOAK_PAGE, { timeout: 30_000 })
    await page.locator('input[name=username]').fill(email)
    await page.locator('input[name=password]').fill(CITIZEN_PASSWORD)
    await page.locator('#kc-login').click()

    // ---- and brings them back to the garage application, its card marked
    await page.waitForURL(/\/citizen\/apply\?kind=garage/, { timeout: 30_000 })
    // (the portal names it as its chooser does: the garage or charging licence)
    await expect(page.locator('li[data-chosen="true"]')).toContainText('গ্যারেজ বা চার্জিং লাইসেন্স')

    // ---- signed in now: the e-rickshaw card opens the registration form itself
    await page.goto(`${CITIZEN_URL}/`)
    const erickshaw = page.locator('#service-cards .card', { hasText: 'ই-রিকশা নিবন্ধন' })
    await erickshaw.getByRole('link', { name: 'নতুন আবেদন' }).click()
    await page.waitForURL(/\/citizen\/apply\/erickshaw/, { timeout: 30_000 })
  } finally {
    await context.close()
    await deleteKeycloakUser(await findKeycloakUserId(email))
  }
})
