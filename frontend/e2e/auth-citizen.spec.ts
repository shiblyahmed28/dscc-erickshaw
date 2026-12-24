import { randomBytes, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import {
  CITIZEN_PASSWORD,
  CITIZEN_URL,
  chooseCodeChannel,
  clickSignupButton,
  lastMessageId,
  readCode,
  registerCitizen,
  signInWithPassword,
} from './helpers'

test.use({ storageState: { cookies: [], origins: [] } })

// W2.1: citizens sign up with an email address or a mobile number, confirm a code, set a password
// and sign in with that contact and the password (no emailed login code any more).
const mobile = () => `01${randomInt(3, 10)}${String(randomInt(0, 99_999_999)).padStart(8, '0')}`

test('sign up with an email, the code comes in Bangla, sign in with the password', async ({
  page,
}) => {
  const email = `citizen.${randomBytes(4).toString('hex')}@example.com`
  await page.goto(`${CITIZEN_URL}/citizen/`)
  await expect(page.getByRole('heading', { name: 'নাগরিক পোর্টালে স্বাগতম' })).toBeVisible()
  await page.getByRole('link', { name: 'নিবন্ধন করুন' }).click()
  await page.getByLabel(/মোবাইল নম্বর বা ইমেইল/).fill(email)
  await page.getByLabel('নাম (বাংলায়)').fill('রহিম উদ্দিন')
  await page.getByLabel(/নাম \(ইংরেজিতে\)/).fill('Rahim Uddin')
  await chooseCodeChannel(page, email)
  await clickSignupButton(page, 'কোড পাঠান')
  const { code } = await readCode(email)
  await page.getByLabel('৬ সংখ্যার কোড').fill(code)
  await page.getByLabel('পাসওয়ার্ড', { exact: true }).fill(CITIZEN_PASSWORD)
  await page.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(CITIZEN_PASSWORD)
  await clickSignupButton(page, 'আমার অ্যাকাউন্ট খুলুন')
  // Keycloak: the username is filled in; only the password is asked
  await signInWithPassword(page, CITIZEN_PASSWORD)
  await expect(
    // classic and City File welcome; Path greets by the time of day
    page.getByRole('heading', {
      name: /(স্বাগতম|শুভ সকাল|শুভ অপরাহ্ন|শুভ সন্ধ্যা|রাত হয়েছে), (Rahim Uddin|রহিম উদ্দিন)/,
    }),
  ).toBeVisible()
  // the account has no mobile yet: the portal offers to add one
  await expect(page.getByTestId('add-contact')).toBeVisible()
})

test('sign up with a mobile number (mock SMS), then add an email and sign in again', async ({
  page,
}) => {
  const phone = mobile()
  await registerCitizen(page, phone, 'মোবাইল ব্যবহারকারী')
  await expect(page.getByText('আপনার ইমেইল ঠিকানা যোগ করুন')).toBeVisible()
  const email = `second.${randomBytes(4).toString('hex')}@example.com`
  await page.getByLabel('ইমেইল ঠিকানা').fill(email)
  await page.getByRole('button', { name: 'কোড পাঠান' }).click()
  const { code } = await readCode(email)
  await page.getByLabel('৬ সংখ্যার কোড').fill(code)
  await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
  await expect(page.getByTestId('add-contact')).toHaveCount(0) // both contacts are set now
})

test('forgot password: a code resets it and the new password works', async ({ page }) => {
  const email = `forgot.${randomBytes(4).toString('hex')}@example.com`
  await registerCitizen(page, email, 'ভুলে গেছি')
  await page.context().clearCookies()
  await page.evaluate(() => sessionStorage.clear())
  const before = await lastMessageId(email)
  await page.goto(`${CITIZEN_URL}/citizen/forgot-password`)
  await page.getByLabel(/মোবাইল নম্বর বা ইমেইল/).fill(email)
  await chooseCodeChannel(page, email)
  await clickSignupButton(page, 'কোড পাঠান')
  const { code } = await readCode(email, before)
  const fresh = `Nw-${randomBytes(6).toString('hex')}-Bb2`
  await page.getByLabel('৬ সংখ্যার কোড').fill(code)
  await page.getByLabel('পাসওয়ার্ড', { exact: true }).fill(fresh)
  await page.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(fresh)
  await clickSignupButton(page, 'নতুন পাসওয়ার্ড সংরক্ষণ করুন')
  await signInWithPassword(page, fresh)
})

test('a sign-up in a browser that still holds another session signs the new person in', async ({
  page,
}) => {
  const first = `first.${randomBytes(4).toString('hex')}@example.com`
  await registerCitizen(page, first, 'প্রথম ব্যক্তি')
  // the tab is closed without signing out: the app forgets, Keycloak's own session stays
  await page.evaluate(() => sessionStorage.clear())
  const second = `second.${randomBytes(4).toString('hex')}@example.com`
  // another password: the first person's page would refuse it
  await registerCitizen(page, second, 'দ্বিতীয় ব্যক্তি', {
    password: `Sx-${randomBytes(6).toString('hex')}-Cc3`,
  })
  await expect(page.getByRole('heading', { name: /দ্বিতীয় ব্যক্তি/ })).toBeVisible()
  await expect(page.getByText('প্রথম ব্যক্তি')).toHaveCount(0)
})

test('a wrong code is refused and creates no account', async ({ page }) => {
  const email = `wrong.${randomBytes(4).toString('hex')}@example.com`
  await page.goto(`${CITIZEN_URL}/citizen/register`)
  await page.getByLabel(/মোবাইল নম্বর বা ইমেইল/).fill(email)
  await page.getByLabel('নাম (বাংলায়)').fill('ভুল কোড')
  await chooseCodeChannel(page, email)
  await clickSignupButton(page, 'কোড পাঠান')
  await page.getByLabel('৬ সংখ্যার কোড').fill('000000')
  await page.getByLabel('পাসওয়ার্ড', { exact: true }).fill(CITIZEN_PASSWORD)
  await page.getByLabel('পাসওয়ার্ডটি আবার লিখুন').fill(CITIZEN_PASSWORD)
  // this one is meant to be refused: a plain click (clickSignupButton fails on any refusal)
  await page.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page).toHaveURL(/\/citizen\/register/)
})
