import { expect, test } from '@playwright/test'
import { CITIZEN_URL } from './helpers'

// X10.8: an administrator adds a notice in Homepage management, sees it in the draft preview before
// it is public, publishes it, and the public homepage shows it; then removes it and publishes again.
// The officer is the shared e2e officer (a super administrator).

const TITLE_BN = `ই২ই নোটিশ ${Date.now() % 100000}`
const TITLE_EN = `E2E notice ${Date.now() % 100000}`

test('add a notice, publish it, see it on the public page, then remove it', async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000)
  await page.goto('/officer/settings/homepage')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('হোমপেজ ব্যবস্থাপনা', {
    timeout: 30_000,
  })

  await page.getByRole('tab', { name: 'নোটিশ' }).click()
  const form = page.locator('form').first()
  await form.getByLabel('বাংলা').first().fill(TITLE_BN)
  await form.getByLabel('English').first().fill(TITLE_EN)
  await form.getByRole('button', { name: 'নোটিশ যোগ করুন' }).click()
  // the list shows the title in the language of the page (X11)
  await expect(page.getByText(TITLE_BN).first()).toBeVisible()

  // an unpublished change is flagged, and the public page does not show it yet
  await expect(page.getByText('খসড়ায় এমন পরিবর্তন আছে')).toBeVisible()
  const publicContext = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  })
  const pub = await publicContext.newPage()
  await pub.goto(`${CITIZEN_URL}/#/p/notices`)
  await expect(pub.locator('ul.notice li').first()).toBeVisible()
  await expect(pub.locator('main')).not.toContainText(TITLE_BN)

  await page.getByRole('button', { name: 'প্রকাশ করুন' }).click()
  await expect(page.getByText('খসড়া ও চালু সংস্করণ একই।')).toBeVisible()

  await pub.goto(`${CITIZEN_URL}/#/p/notices`)
  await pub.reload()
  await expect(pub.locator('main')).toContainText(TITLE_BN)
  // and in English
  await pub.locator('#lang-switch button[data-lang="en"]').click()
  await expect(pub.locator('main')).toContainText(TITLE_EN)

  // remove it again and publish, so the dev site is as it was
  const row = page.locator('li', { hasText: TITLE_BN }).first()
  await row.getByRole('button', { name: 'সরান' }).click()
  await page.getByRole('button', { name: 'প্রকাশ করুন' }).click()
  await expect(page.getByText('খসড়া ও চালু সংস্করণ একই।')).toBeVisible()
  await publicContext.close()
})
