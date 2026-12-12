import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { banglaTag, CITIZEN_URL, pickE2eArea, registerCitizen } from '../helpers'

// X12.7: the pictures for docs/UI_GUIDE.md and MANUALS.md: the same four screens in the three looks
// (dashboard, register, a file, the citizen's home). Not a test: it runs only with E2E_SHOTS=1,
// writes to e2e/.shots/ and the images are copied by hand to docs/images/ui-styles/ (see
// docs/UI_GUIDE.md §1a):
//
//   docker compose --profile e2e run --rm -e E2E_STYLE=classic -e E2E_SHOTS=1 e2e e2e/style/screens.spec.ts

test.skip(process.env.E2E_SHOTS !== '1', 'pictures for the documents, on demand')

const OUT = '/app/e2e/.shots'
const STYLES = ['classic', 'nothi', 'poth'] as const
const SIZE = { width: 1280, height: 800 }

async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  // the query devtools button of the development build is not part of the product
  await page.addStyleTag({
    content: '[class*="tsqd"], .tsqd-parent-container { display: none !important }',
  })
  await page.waitForTimeout(800)
}

test.describe('officer screens', () => {
  for (const ui of STYLES) {
    test(`officer ${ui}`, async ({ page }) => {
      test.setTimeout(120_000)
      await page.setViewportSize(SIZE)
      await page.goto(`/officer/?ui=${ui}`)
      await expect(page.getByRole('region', { name: 'মূল সংখ্যা' })).toBeVisible({
        timeout: 30_000,
      })
      await settle(page)
      await page.screenshot({ path: `${OUT}/${ui}-dashboard.png` })

      await page.goto('/officer/applications')
      const first = page.getByRole('table').first().getByRole('link').first()
      await expect(first).toBeVisible({ timeout: 30_000 })
      await settle(page)
      await page.screenshot({ path: `${OUT}/${ui}-register.png` })

      await first.click()
      await expect(page).toHaveURL(/\/officer\/applications\/[0-9a-f-]{36}/)
      await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible({ timeout: 30_000 })
      await settle(page)
      await page.screenshot({ path: `${OUT}/${ui}-file.png` })
    })
  }
})

test.describe('citizen home', () => {
  test.use({ storageState: { cookies: [], origins: [] } })
  test('citizen home in each look', async ({ page }) => {
    test.setTimeout(240_000)
    const tag = randomBytes(3).toString('hex')
    const nid = `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
    await page.setViewportSize({ width: 430, height: 900 })
    await page.goto(`${CITIZEN_URL}/citizen/?ui=classic`)
    await registerCitizen(page, `shots.${tag}@example.com`, 'রহিম উদ্দিন')
    await page.goto(`${CITIZEN_URL}/citizen/profile`)
    await page.getByLabel('এনআইডি নম্বর').fill(nid)
    await page.getByRole('button', { name: 'এগিয়ে যান' }).click()
    await page.getByLabel('নাম (বাংলা)').fill(`রহিম উদ্দিন ${banglaTag(tag)}`)
    await page.getByLabel('জন্ম তারিখ').fill('1988-03-12')
    await page.getByLabel('লিঙ্গ').selectOption('MALE')
    await pickE2eArea(page)
    await page.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
    await expect(page).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })
    for (const ui of STYLES) {
      await page.goto(`${CITIZEN_URL}/citizen/home?ui=${ui}`)
      await expect(page.locator('html')).toHaveAttribute('data-ui', ui)
      await settle(page)
      await page.screenshot({ path: `${OUT}/${ui}-citizen.png` })
    }
  })
})
