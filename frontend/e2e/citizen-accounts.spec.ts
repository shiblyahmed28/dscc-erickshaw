import { randomBytes, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import {
  CITIZEN_PASSWORD,
  CITIZEN_URL,
  deleteKeycloakUser,
  findKeycloakUserIdByUsername,
  registerCitizen,
  signInWithPassword,
  KEYCLOAK_PAGE,
} from './helpers'

// X9.3: the super administrator (here the e2e DSCC administrator) finds a citizen by mobile,
// changes the mobile, and the citizen signs in with the new number at once — the old one no longer
// works. The change is in the account's history. Lock and unlock close the loop.

const mobile = () => `01${randomInt(3, 10)}${String(randomInt(0, 99_999_999)).padStart(8, '0')}`

test('an officer changes a citizen mobile; the citizen signs in with the new one, then lock and unlock', async ({
  page,
  browser,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  const oldMobile = mobile()
  const newMobile = mobile()
  const name = `পরীক্ষা নাগরিক ${tag}`
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })

  const signedUp = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  let username = oldMobile
  try {
    await registerCitizen(await signedUp.newPage(), oldMobile, name)

    // ---- find the account by its mobile and open it
    await page.goto('/officer/citizen-accounts')
    await page.getByLabel('খুঁজুন', { exact: true }).fill(oldMobile)
    await page.getByRole('button', { name: 'খুঁজুন', exact: true }).click()
    await page.getByRole('link', { name }).click()
    await expect(page.getByText(oldMobile).first()).toBeVisible()

    // ---- change the mobile (a reason is needed)
    await page.getByRole('button', { name: 'লগইন তথ্য বদল' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('নতুন মোবাইল').fill(newMobile)
    await dialog.getByRole('textbox').last().fill(`X9.3 ${tag}: পুরনো সিম হারিয়েছে`)
    await dialog.getByRole('button', { name: 'বদলান' }).click()
    await expect(page.getByText('লগইন তথ্য বদলানো হয়েছে').first()).toBeVisible()
    username = newMobile

    // ---- the history shows the change, old → new
    await page.getByRole('tab', { name: 'ইতিহাস' }).click()
    const changed = page.getByRole('row').filter({ hasText: 'লগইন তথ্য বদল' }).first()
    await expect(changed).toBeVisible()
    await changed.getByText('বিস্তারিত দেখুন').click()
    await expect(changed.getByText(newMobile.slice(1)).first()).toBeVisible()

    // ---- the citizen signs in with the new mobile; the old one is refused
    const fresh = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    try {
      const citizen = await fresh.newPage()
      await citizen.goto(`${CITIZEN_URL}/citizen/home`)
      await signInWithPassword(citizen, CITIZEN_PASSWORD, newMobile)
      await expect(citizen).toHaveURL(/\/citizen\/home/)
    } finally {
      await fresh.close()
    }
    const stale = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    try {
      const citizen = await stale.newPage()
      await citizen.goto(`${CITIZEN_URL}/citizen/home`)
      await citizen.waitForURL(KEYCLOAK_PAGE)
      await citizen.locator('input[name=username]').fill(oldMobile)
      await citizen.locator('input[name=password]').fill(CITIZEN_PASSWORD)
      await citizen.locator('#kc-login').click()
      await expect(citizen).toHaveURL(KEYCLOAK_PAGE) // not signed in
    } finally {
      await stale.close()
    }

    // ---- lock: the citizen cannot sign in; unlock: they can again
    await page.getByRole('tab', { name: 'পরিচিতি' }).click()
    await page.getByRole('button', { name: 'লক করুন', exact: true }).click()
    const lock = page.getByRole('dialog')
    await lock.getByRole('textbox').fill(`X9.3 ${tag}: পরীক্ষা`)
    await lock.getByRole('button', { name: 'লক করুন', exact: true }).click()
    await expect(page.getByText('অ্যাকাউন্ট লক করা হয়েছে').first()).toBeVisible()
    const blocked = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    try {
      const citizen = await blocked.newPage()
      await citizen.goto(`${CITIZEN_URL}/citizen/home`)
      await citizen.waitForURL(KEYCLOAK_PAGE)
      await citizen.locator('input[name=username]').fill(newMobile)
      await citizen.locator('input[name=password]').fill(CITIZEN_PASSWORD)
      await citizen.locator('#kc-login').click()
      await expect(citizen).toHaveURL(KEYCLOAK_PAGE)
    } finally {
      await blocked.close()
    }
    await page.getByRole('button', { name: 'আনলক করুন', exact: true }).click()
    const unlock = page.getByRole('dialog')
    await unlock.getByRole('textbox').fill(`X9.3 ${tag}: ঠিক আছে`)
    await unlock.getByRole('button', { name: 'আনলক করুন', exact: true }).click()
    await expect(page.getByText('অ্যাকাউন্ট আনলক করা হয়েছে').first()).toBeVisible()
  } finally {
    await signedUp.close()
    await deleteKeycloakUser(await findKeycloakUserIdByUsername(username))
  }
})
