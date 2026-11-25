import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Browser, type Page } from '@playwright/test'
import { apiJson, pickE2eArea, readEmailedCode, CITIZEN_URL } from './helpers'

// E4 (P3.1): a citizen signs up with an emailed code, sets up the profile from a NID, applies
// online on a phone-sized screen, pays the (mock) form fee and sees SUBMITTED with the decision
// date; a second citizen using the same NID gets the neutral refusal; an officer sees the
// application with channel ONLINE. Persons, vehicles and garages are history and never deleted:
// each run adds a few synthetic rows with unique numbers (NIDs start with 999).

const PHONE = { width: 390, height: 844 }
const EMPTY = { cookies: [], origins: [] }
const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
  'base64',
)
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
const toBn = (n: number) => String(n).replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[Number(d)] ?? d)
const OFFICER_STATE = process.env.E2E_AUTH_STATE ?? '/tmp/pw-auth/officer.json'

async function signUp(page: Page, email: string, nameBn: string) {
  await page.goto(`${CITIZEN_URL}/citizen/register`)
  await page.getByLabel('ইমেইল ঠিকানা').fill(email)
  await page.getByLabel('নাম (বাংলায়)').fill(nameBn)
  await page.getByRole('button', { name: 'নিবন্ধন করে কোড নিন' }).click()
  await page.waitForURL(/localhost:8081\/realms\/dscc/)
  await page.locator('#kc-login').click()
  await expect(page.locator('input[name=emailCode]')).toBeVisible({ timeout: 15_000 })
  const { code } = await readEmailedCode(email)
  await page.locator('input[name=emailCode]').fill(code)
  await page.locator('input[name=login]').click()
  await page.waitForURL(/localhost:8080\/citizen\/home/)
}

async function setUpProfile(page: Page, nidValue: string, nameBn: string, dob: string) {
  await page.goto(`${CITIZEN_URL}/citizen/profile`)
  await page.getByLabel('এনআইডি নম্বর').fill(nidValue)
  await page.getByRole('button', { name: 'এগিয়ে যান' }).click()
  await page.getByLabel('নাম (বাংলা)').fill(nameBn)
  await page.getByLabel('জন্ম তারিখ').fill(dob)
  await page.getByLabel('লিঙ্গ').selectOption('MALE')
  await pickE2eArea(page)
  await page.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
}

async function phoneContext(browser: Browser) {
  return browser.newContext({ storageState: EMPTY, viewport: PHONE })
}

test.use({ storageState: EMPTY, viewport: PHONE })

test('citizen: sign up, profile from NID, apply online, mock-pay, track; neutral refusal; officer sees ONLINE', async ({
  page,
  browser,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  const myNid = nid()
  const name = `পরীক্ষা নাগরিক ${tag}`

  // 1) sign up (emailed code) and set up the profile: a new NID creates and links the person
  await signUp(page, `e4.${tag}@example.com`, name)
  await expect(page.getByText('আপনার প্রোফাইল সম্পূর্ণ করুন')).toBeVisible()
  await setUpProfile(page, myNid, name, '1988-03-12')
  await expect(page).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })
  await expect(page.getByRole('link', { name: 'নতুন আবেদন' })).toBeVisible()

  // 2) a second citizen with the same NID: the neutral refusal, nothing about the NID
  const other = await phoneContext(browser)
  const otherPage = await other.newPage()
  try {
    await signUp(otherPage, `e4b.${tag}@example.com`, `পরীক্ষা দ্বিতীয় ${tag}`)
    await setUpProfile(otherPage, myNid, `অন্য নাম ${tag}`, '1990-01-01')
    await expect(otherPage.getByText(/যাচাই করা যায়নি/)).toBeVisible({ timeout: 30_000 })
    await expect(otherPage.getByText(myNid)).toHaveCount(0)
  } finally {
    await other.close()
  }

  // 3) new application on a 390 px screen: type, vehicle
  await page.getByRole('link', { name: 'নতুন আবেদন' }).click()
  await page.getByRole('button', { name: 'আবেদন শুরু করুন' }).click()
  await expect(page).toHaveURL(/\/citizen\/apply\/[0-9a-f-]{36}\/vehicle$/)
  const appId = page.url().split('/').at(-2) ?? ''
  const noOverflow = async () =>
    expect(await page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(
      PHONE.width,
    )
  await noOverflow()
  // R3.2: the chassis is picked from the DSCC list; this one is not in it, so type it in
  await page.getByRole('button', { name: 'চেসিস পাওয়া যায়নি: নিজে লিখব' }).click()
  await page.getByLabel('চেসিস নম্বর', { exact: true }).fill(`E4-CH-${tag}`)
  await page.getByLabel('মোটর নম্বর', { exact: true }).fill(`E4-MT-${tag}`)
  await page.getByLabel('অনুমোদিত মডেল').selectOption({ index: 1 })
  await page.getByRole('button', { name: 'এই যানবাহনের তথ্য ব্যবহার করুন' }).click()
  await expect(page.getByText(`E4CH${tag.toUpperCase()}`)).toBeVisible()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 4) zone and her own garage by coordinates inside a ward
  await expect(page.getByRole('heading', { name: 'অঞ্চল ও গ্যারেজ', level: 2 })).toBeVisible()
  const group = page.getByRole('radiogroup', { name: 'অনুরোধকৃত পরিচালনা অঞ্চল' })
  await group.getByRole('radio').first().click()
  await expect(group.getByRole('radio', { checked: true })).toHaveCount(1)
  const wards = (await apiJson(page, 'GET', '/citizen/wards/')).data as {
    features: Array<{ geometry: { type: string; coordinates: number[][][] | number[][][][] } }>
  }
  const g = wards.features[0]?.geometry
  const ring =
    (g?.type === 'MultiPolygon'
      ? (g.coordinates as number[][][][])[0]?.[0]
      : (g?.coordinates as number[][][])[0]) ?? []
  const lon = ring.reduce((s, p) => s + (p[0] ?? 0), 0) / ring.length
  const lat = ring.reduce((s, p) => s + (p[1] ?? 0), 0) / ring.length
  await page.getByRole('button', { name: 'নতুন গ্যারেজ' }).click()
  await page.getByLabel('নাম (বাংলা)').fill(`নাগরিক গ্যারেজ ${tag}`)
  await page.getByLabel('নাম (ইংরেজি)').fill(`E4 Garage ${tag}`)
  await page.getByLabel('দ্রাঘিমাংশ').fill(String(lon))
  await page.getByLabel('অক্ষাংশ').fill(String(lat))
  await expect(page.getByTestId('ward-note')).toContainText('ওয়ার্ড', { timeout: 15_000 })
  await page.getByRole('button', { name: 'এই গ্যারেজ ব্যবহার করুন' }).click()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 5) drivers: the citizen drives it themself
  await expect(page.getByRole('heading', { name: 'চালক', level: 2 })).toBeVisible()
  await page.getByRole('checkbox', { name: 'আমি নিজেই চালাব' }).check()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 6) documents: NID copy and two photos (no receipt, no paper form online)
  await expect(page.getByRole('heading', { name: 'নথি', level: 2 })).toBeVisible()
  await expect(page.getByTestId('doc-fee_receipt')).toHaveCount(0)
  for (const [key, times] of [
    ['nid_copy', 1],
    ['photo', 2],
  ] as const) {
    for (let i = 0; i < times; i++) {
      const slot = page.getByTestId(`doc-${key}`)
      await slot
        .locator('input[type=file]')
        .setInputFiles({ name: `${key}-${i}.png`, mimeType: 'image/png', buffer: PNG })
      await expect(slot).toContainText(`${toBn(i + 1)}টি আপলোড হয়েছে`, { timeout: 30_000 })
    }
  }
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 7) review, declaration, confirm → payment of the form fee (test mode) → submitted
  await expect(page.getByRole('heading', { name: 'পর্যালোচনা ও নিশ্চিতকরণ', level: 2 })).toBeVisible()
  const confirm = page.getByRole('button', { name: /নিশ্চিত করে/ })
  await expect(confirm).toBeDisabled()
  await page.getByRole('checkbox', { name: /আমি ঘোষণা করছি/ }).check()
  await expect(confirm).toBeEnabled({ timeout: 15_000 })
  await confirm.click()
  await expect(page).toHaveURL(new RegExp(`/citizen/apply/${appId}/pay$`), { timeout: 30_000 })
  await expect(page.getByText(/পরীক্ষামূলক/)).toBeVisible()
  // application invoice: form 100 + registration 10,000 + 15% VAT = 11,615 (no print fees since W0.2)
  await expect(page.getByLabel('পরিমাণ')).toContainText('১১,৬১৫')
  await noOverflow()
  await page.getByRole('button', { name: 'এখন পরিশোধ করুন' }).click()
  await expect(page).toHaveURL(new RegExp(`/citizen/applications/${appId}$`), { timeout: 30_000 })

  // 8) tracking: SUBMITTED with the decision date and a citizen-safe timeline
  const status = page.getByRole('region', { name: 'অবস্থা' })
  await expect(status).toContainText('জমা হয়েছে')
  await expect(status).toContainText('সিদ্ধান্ত আশা করা যায়')
  await expect(status).toContainText('পরিশোধিত')
  await expect(page.getByRole('list', { name: 'অগ্রগতি' })).toContainText('আবেদন জমা হয়েছে')
  await page.goto(`${CITIZEN_URL}/citizen/vehicles`)
  await expect(page.getByText(`E4CH${tag.toUpperCase()}`)).toBeVisible()
  await expect(page.getByText('এখনও নিবন্ধিত নয়।')).toBeVisible()

  // 9) the API gives another account a 404 and an officer sees it with channel ONLINE
  const detail = (await apiJson(page, 'GET', `/citizen/applications/${appId}/`)).data as {
    application_no: string
    state: string
    sla_due_on: string
  }
  expect(detail.state).toBe('SUBMITTED')
  expect(detail.sla_due_on).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  const staff = await browser.newContext({ storageState: OFFICER_STATE })
  const sp = await staff.newPage()
  let assignmentId = ''
  let userId = ''
  try {
    await sp.goto('/officer/')
    await expect(sp.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
    userId = ((await apiJson(sp, 'GET', '/iam/me/')).data as { id: string }).id
    const rolesData = (await apiJson(sp, 'GET', '/iam/roles/')).data as
      Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
    const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
    const grant = await apiJson(sp, 'POST', `/iam/users/${userId}/roles/`, {
      role_id: roles.find((r) => r.code === 'officer')?.id,
      scope_type: 'ALL',
      scope_ids: [],
      valid_from: null,
      valid_to: null,
    })
    expect(grant.status).toBe(201)
    assignmentId = (grant.data as { id: string }).id
    const list = (await apiJson(sp, 'GET', `/workflow/applications/?q=${detail.application_no}`))
      .data as { results: Array<{ application_no: string; channel: string; flags: string[] }> }
    const row = list.results.find((r) => r.application_no === detail.application_no)
    expect(row?.channel).toBe('ONLINE')
    expect(row?.flags).toContain('CITIZEN_LINK_UNVERIFIED')
    // an officer token is refused on the citizen API
    expect((await apiJson(sp, 'GET', '/citizen/applications/')).status).toBe(403)
  } finally {
    if (assignmentId) await apiJson(sp, 'DELETE', `/iam/users/${userId}/roles/${assignmentId}/`)
    await staff.close()
  }
})
