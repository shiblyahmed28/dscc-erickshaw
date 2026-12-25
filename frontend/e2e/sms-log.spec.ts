import { randomBytes, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { CITIZEN_URL, clickSignupButton, chooseCodeChannel, readCode } from './helpers'

// X11 (workflow 10): the SMS log. A visitor asks for a sign-up code by SMS; the officer finds the
// message by its number: the number in full, sent, and the code itself never shown.

test('the SMS log finds a message by number and never shows a one-time code', async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000)
  const tag = randomBytes(3).toString('hex')
  const mobile = `016${String(randomInt(0, 99_999_999)).padStart(8, '0')}`

  const visitor = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  let code = ''
  try {
    const signUp = await visitor.newPage()
    await signUp.goto(`${CITIZEN_URL}/citizen/register`)
    await signUp.getByLabel(/মোবাইল নম্বর বা ইমেইল/).fill(mobile)
    await signUp.getByLabel('নাম (বাংলায়)').fill('পরীক্ষা আবেদনকারী')
    await signUp.getByLabel(/নাম \(ইংরেজিতে\)/).fill(`SMS Log ${tag}`)
    await chooseCodeChannel(signUp, mobile)
    await clickSignupButton(signUp, 'কোড পাঠান')
    code = (await readCode(mobile)).code
  } finally {
    await visitor.close()
  }

  await page.goto('/officer/admin/sms-log')
  const filters = page.getByRole('form', { name: 'এসএমএস লগের ছাঁকনি' })
  await expect(filters).toBeVisible({ timeout: 30_000 })
  await filters.getByLabel('মোবাইল নম্বর').fill(mobile)
  await filters.getByRole('button', { name: 'ছাঁকুন' }).click()

  const table = page.getByRole('table')
  const rows = table.locator('tbody tr')
  await expect(rows).toHaveCount(1, { timeout: 30_000 })
  await expect(rows).toContainText(mobile.slice(1)) // in full: no masking for staff
  await expect(rows).toContainText('OTP (hidden)')
  await expect(rows).toContainText('পাঠানো হয়েছে')
  expect(await page.content(), 'the code is nowhere on the page').not.toContain(code)

  // the other filters work on the same row: refused messages only, then one-time codes only
  await filters.getByLabel('অবস্থা').selectOption('FAILED_PERMANENT')
  await filters.getByRole('button', { name: 'ছাঁকুন' }).click()
  await expect(page.getByText('এখনও কোনো টেক্সট বার্তা নেই।')).toBeVisible()
  await filters.getByLabel('অবস্থা').selectOption('SENT')
  await filters.getByLabel('এককালীন কোড').selectOption('1')
  await filters.getByRole('button', { name: 'ছাঁকুন' }).click()
  await expect(rows).toHaveCount(1)
})
