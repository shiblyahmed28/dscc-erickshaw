import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Browser, type Page } from '@playwright/test'
import { apiJson, banglaTag, pickE2eArea, registerCitizen, CITIZEN_URL, MAILPIT } from './helpers'
import {
  confirmBooking,
  grantRoles,
  issueFromInspection,
  revokeRoles,
  upload,
  waitForState,
} from './workflow-helpers'
import { makeChassis, makeGarage } from './workflow-helpers'
import { makePng } from './images'

// E4 (P3.1): a citizen signs up with an emailed code, sets up the profile from a NID, applies
// online on a phone-sized screen, pays the (mock) form fee and sees SUBMITTED with the decision
// date; a second citizen using the same NID gets the neutral refusal; an officer sees the
// application with channel ONLINE. Persons, vehicles and garages are history and never deleted:
// each run adds a few synthetic rows with unique numbers (NIDs start with 999).

const PHONE = { width: 390, height: 844 }
const EMPTY = { cookies: [], origins: [] }
const PNG = makePng(800, 600)
const SIGNATURE = makePng(400, 120)
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
const toBn = (n: number) => String(n).replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[Number(d)] ?? d)
const OFFICER_STATE = process.env.E2E_AUTH_STATE ?? '/tmp/pw-auth/officer.json'

async function signUp(page: Page, email: string, nameBn: string) {
  await registerCitizen(page, email, nameBn)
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

// the officer's menu is a drawer on a phone in City File and Path, so the page's `main` shows the
// shell has loaded
test.use({ storageState: EMPTY, viewport: PHONE })

test('citizen: sign up, profile from NID, apply online, mock-pay, track; neutral refusal; officer sees ONLINE', async ({
  page,
  browser,
}) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')
  const myNid = nid()
  const name = `পরীক্ষা নাগরিক ${banglaTag(tag)}`

  // an officer records the sale and approves a garage first (X2.2: neither can be typed in)
  const setup = await browser.newContext({ storageState: OFFICER_STATE })
  const setupPage = await setup.newPage()
  await setupPage.goto('/officer/')
  await expect(setupPage.getByRole('main')).toBeVisible({ timeout: 30_000 })
  const chassis = await makeChassis(setupPage, tag, 'E4')
  const garageId = await makeGarage(setupPage)
  await setup.close()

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
    await signUp(otherPage, `e4b.${tag}@example.com`, `পরীক্ষা দ্বিতীয় ${banglaTag(tag)}`)
    await setUpProfile(otherPage, myNid, `অন্য নাম ${banglaTag(tag)}`, '1990-01-01')
    await expect(otherPage.getByText(/যাচাই করা যায়নি/)).toBeVisible({ timeout: 30_000 })
    await expect(otherPage.getByText(myNid)).toHaveCount(0)
  } finally {
    await other.close()
  }

  // 3) new application on a 390 px screen: type, vehicle
  await page.getByRole('link', { name: 'নতুন আবেদন' }).click()
  // X3.2: the chooser comes first (e-rickshaw registration or one of the licences)
  await page.getByRole('link', { name: 'ই-রিকশা নিবন্ধন' }).click()
  await page.getByRole('button', { name: 'ফরম কিনতে এগিয়ে যান' }).click()
  // W5.2: buy the form first (test mode); the application number is issued on payment
  await expect(page).toHaveURL(/\/citizen\/apply\/[0-9a-f-]{36}\/pay$/)
  const appId = page.url().split('/').at(-2) ?? ''
  const noOverflow = async () =>
    expect(await page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(
      PHONE.width,
    )
  await noOverflow()
  await expect(page.getByRole('heading', { name: 'ফরম কিনুন', level: 2 })).toBeVisible()
  await expect(page.getByLabel('ফরমের ফি')).toContainText(/১(০০|১৫)/)
  await page.getByRole('button', { name: 'পরিশোধ (পরীক্ষা)' }).click()
  await expect(page).toHaveURL(/\/citizen\/apply\/[0-9a-f-]{36}\/vehicle$/, { timeout: 30_000 })
  // X2.2: the chassis is found by its number and the sale code (an officer recorded both); a
  // wrong code gets the same neutral text every time and says nothing about the chassis
  await page.getByLabel('চেসিস নম্বর', { exact: true }).fill(chassis.number)
  const refusals = new Set<string>()
  for (const wrong of ['WRONG-1', 'WRONG-2', 'WRONG-3']) {
    await page.getByLabel('বিক্রয় কোড', { exact: true }).fill(wrong)
    await page.getByRole('button', { name: 'যাচাই করুন' }).click()
    await expect(page.getByTestId('chassis-refused')).toBeVisible()
    refusals.add((await page.getByTestId('chassis-refused').textContent()) ?? '')
  }
  expect(refusals.size).toBe(1)
  await page.getByLabel('বিক্রয় কোড', { exact: true }).fill(chassis.saleCode.toLowerCase())
  await page.getByRole('button', { name: 'যাচাই করুন' }).click()
  await expect(page.getByTestId('chassis-found')).toBeVisible()
  await page.getByRole('button', { name: 'এই চেসিস নিন' }).click()
  await expect(page.getByText(`E4CH${tag.toUpperCase()}`)).toBeVisible()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 4) zone and an approved garage with a free place (a citizen cannot add one)
  await expect(page.getByRole('heading', { name: 'অঞ্চল ও গ্যারেজ', level: 2 })).toBeVisible()
  const group = page.getByRole('radiogroup', { name: 'অনুরোধকৃত পরিচালনা অঞ্চল' })
  await group.getByRole('radio').first().click()
  await expect(group.getByRole('radio', { checked: true })).toHaveCount(1)
  await expect(page.getByRole('button', { name: 'নতুন গ্যারেজ' })).toHaveCount(0)
  await page
    .getByRole('list', { name: 'বিদ্যমান গ্যারেজ বাছুন' })
    .locator('li', { has: page.getByTestId(`garage-free-${garageId}`) })
    .getByRole('button', { name: 'এই গ্যারেজ ব্যবহার করুন' })
    .click()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 5) drivers: the citizen drives it themself
  await expect(page.getByRole('heading', { name: 'চালক', level: 2 })).toBeVisible()
  await page.getByRole('checkbox', { name: 'আমি নিজেই চালাব' }).check()
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 6) documents: NID copy, two photos and the signature picture (no receipt, no paper form online)
  await expect(page.getByRole('heading', { name: 'নথি', level: 2 })).toBeVisible()
  await expect(page.getByTestId('doc-fee_receipt')).toHaveCount(0)
  for (const [key, times] of [
    ['nid_copy', 1],
    ['photo', 2],
    ['signature', 1],
  ] as const) {
    for (let i = 0; i < times; i++) {
      const slot = page.getByTestId(`doc-${key}`)
      await slot.locator('input[type=file]').setInputFiles({
        name: `${key}-${i}.png`,
        mimeType: 'image/png',
        buffer: key === 'signature' ? SIGNATURE : PNG,
      })
      await expect(slot).toContainText(`${toBn(i + 1)}টি আপলোড হয়েছে`, { timeout: 30_000 })
    }
  }
  await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

  // 7) review, declaration, confirm → Form-1 submitted (the fitness fee is the next stage)
  await expect(page.getByRole('heading', { name: 'পর্যালোচনা ও নিশ্চিতকরণ', level: 2 })).toBeVisible()
  const confirm = page.getByRole('button', { name: /নিশ্চিত করে/ })
  await expect(confirm).toBeDisabled()
  await page.getByRole('checkbox', { name: /আমি ঘোষণা করছি/ }).check()
  await expect(confirm).toBeEnabled({ timeout: 15_000 })
  await confirm.click()
  await expect(page).toHaveURL(new RegExp(`/citizen/applications/${appId}$`), { timeout: 30_000 })
  await noOverflow()

  // 8) tracking: the form fee is paid, the fitness fee is next, and the timeline is citizen-safe
  const status = page.getByRole('region', { name: 'অবস্থা' })
  await expect(status).toContainText('পরিশোধিত')
  await expect(page.getByRole('list', { name: 'অগ্রগতি' })).toContainText('আবেদন জমা হয়েছে')
  await page.goto(`${CITIZEN_URL}/citizen/vehicles`)
  await expect(page.getByText(`E4CH${tag.toUpperCase()}`)).toBeVisible()
  await expect(page.getByText('এখনও নিবন্ধিত নয়।')).toBeVisible()

  // 9) the API gives another account a 404 and an officer sees it with channel ONLINE
  const detail = (await apiJson(page, 'GET', `/citizen/applications/${appId}/`)).data as {
    application_no: string
    state: string
    sla_due_on: string | null
  }
  expect(detail.state).toBe('FITNESS_FEE_DUE')
  // the legal clock starts with the registration fee: no decision date is promised before (X11, I-50)
  expect(detail.sla_due_on).toBeNull()
  const staff = await browser.newContext({ storageState: OFFICER_STATE })
  const sp = await staff.newPage()
  let assignmentId = ''
  let userId = ''
  try {
    await sp.goto('/officer/')
    await expect(sp.getByRole('main')).toBeVisible({ timeout: 30_000 })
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

  // 10) X9.4: the fee is what the citizen has to do: the application page and the to-do card say
  // so with a button; paying changes the next step on screen (book the inspection)
  await page.goto(`${CITIZEN_URL}/citizen/applications/${appId}`)
  await expect(page.getByTestId('next-step')).toHaveAttribute('data-code', 'PAY_FEE')
  await page.goto(`${CITIZEN_URL}/citizen/home`)
  const todo = page.getByTestId('todo-card')
  await expect(todo.getByTestId('next-step')).toHaveAttribute('data-code', 'PAY_FEE')
  await todo.getByRole('link', { name: 'এখনই পরিশোধ করুন' }).click()
  await expect(page).toHaveURL(/\/citizen\/dues\/[0-9a-f-]{36}\/pay/)
  // the dues page opened from the button; the payment itself is taken by the mock gateway, so an
  // officer records it through the API (a citizen's own checkout needs a real gateway page)
  const invoiceId = page.url().split('/').at(-2) ?? ''
  const payer = await browser.newContext({ storageState: OFFICER_STATE })
  try {
    const pp = await payer.newPage()
    await pp.goto('/officer/')
    await expect(pp.getByRole('main')).toBeVisible({ timeout: 30_000 })
    const paid = await apiJson(pp, 'POST', `/finance/invoices/${invoiceId}/mock-pay/`)
    expect(paid.status, JSON.stringify(paid.data)).toBe(200)
  } finally {
    await payer.close()
  }
  await page.goto(`${CITIZEN_URL}/citizen/applications/${appId}`)
  await expect(page.getByTestId('next-step')).toHaveAttribute('data-code', 'BOOK_APPOINTMENT', {
    timeout: 30_000,
  })

  // 11) X10.3 workflow 1: the citizen books the inspection; the police inspect and countersign,
  // DSCC verifies and decides, the registration is issued, and the owner collects the documents
  // with the one-time code that comes to their e-mail
  const tomorrow = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
    Date.now() + 86_400_000,
  )
  const booked = await apiJson(page, 'POST', `/citizen/applications/${appId}/booking/`, {
    dates: [tomorrow],
  })
  expect(booked.status, JSON.stringify(booked.data)).toBe(201)
  const desk = await browser.newContext({ storageState: OFFICER_STATE })
  const op = await desk.newPage()
  await op.goto('/officer/')
  await expect(op.getByRole('main')).toBeVisible({ timeout: 30_000 })
  const held = await grantRoles(op, ['officer', 'cro'])
  // the card prints with the signatory's signature. A development database may have none: the
  // e2e officer signs for the run and the old choice is put back at the end (as the driving spec
  // does with its retake wait)
  const chosen = (await apiJson(op, 'GET', '/iam/signatory/')).data as {
    card: { user_id: string } | null
  }
  let borrowedSignatory = false
  let borrowedSignature = false
  try {
    if (!chosen.card) {
      const profile = (await apiJson(op, 'GET', `/iam/users/${held.me}/profile/`)).data as {
        signature_file?: string | null
      }
      if (!profile.signature_file) {
        const file = await upload(op, 'STAFF_SIGNATURE', SIGNATURE.toString('base64'))
        const signed = await apiJson(op, 'PUT', `/iam/users/${held.me}/profile/signature/`, {
          file_id: file,
        })
        expect(signed.status, JSON.stringify(signed.data)).toBe(200)
        borrowedSignature = true
      }
      const set = await apiJson(op, 'PUT', '/iam/signatory/', { card: held.me })
      expect(set.status, JSON.stringify(set.data)).toBe(200)
      borrowedSignatory = true
    }
    const app = { id: appId, no: detail.application_no }
    await confirmBooking(op, app)
    await waitForState(op, appId, 'INSPECTION_SCHEDULED')
    const registrationId = await issueFromInspection(op, app)
    await waitForState(op, appId, 'READY_FOR_COLLECTION')

    // the documents exist before they are handed over: the Blue Book, and the card printed
    const pdf = async (path: string, method = 'GET') => {
      const res = await apiJson(op, method, path)
      expect(res.status, `${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
      const url = (res.data as { url: string }).url
      const head = await op.evaluate(async (u) => (await (await fetch(u)).text()).slice(0, 5), url)
      expect(head, `${path} is a PDF`).toBe('%PDF-')
    }
    await expect
      .poll(
        async () =>
          (
            (await apiJson(op, 'GET', `/fleet/registrations/${registrationId}/`)).data as {
              documents: { blue_book: boolean }
            }
          ).documents.blue_book,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe(true)
    await pdf(`/fleet/registrations/${registrationId}/blue-book-pdf/`)
    const card = (await apiJson(op, 'GET', `/fleet/registrations/${registrationId}/card-status/`))
      .data as { fee_required: boolean; fee_paid?: boolean }
    if (card.fee_required && !card.fee_paid) {
      const fee = await apiJson(
        op,
        'POST',
        `/fleet/registrations/${registrationId}/card-fee-invoice/`,
      )
      expect(fee.status, JSON.stringify(fee.data)).toBe(201)
      const paid = await apiJson(
        op,
        'POST',
        `/finance/invoices/${(fee.data as { id: string }).id}/mock-pay/`,
      )
      expect(paid.status, JSON.stringify(paid.data)).toBe(200)
    }
    await pdf(`/fleet/registrations/${registrationId}/print-card/`, 'POST')
    await pdf(`/fleet/registrations/${registrationId}/card-pdf/`)

    // the handover: the code goes to the owner's e-mail; the desk types it in
    const started = await apiJson(
      op,
      'POST',
      `/fleet/registrations/${registrationId}/handover/start/`,
      {
        channel: 'EMAIL',
      },
    )
    expect(started.status, JSON.stringify(started.data)).toBe(200)
    const code = await handoverCode(`e4.${tag}@example.com`)
    const done = await apiJson(
      op,
      'POST',
      `/fleet/registrations/${registrationId}/handover/verify/`,
      {
        code,
        // what was printed here: the plate is printed at the plate desk, not in this walk
        items: ['CARD', 'BLUE_BOOK'],
      },
    )
    expect(done.status, JSON.stringify(done.data)).toBe(200)
    await waitForState(op, appId, 'COLLECTED')
  } finally {
    if (borrowedSignatory) await apiJson(op, 'PUT', '/iam/signatory/', { card: null })
    if (borrowedSignature) await apiJson(op, 'DELETE', `/iam/users/${held.me}/profile/signature/`)
    await revokeRoles(op, held.me, held.grants)
    await desk.close()
  }

  // the citizen sees the vehicle registered
  await page.goto(`${CITIZEN_URL}/citizen/vehicles`)
  await expect(page.getByText(`E4CH${tag.toUpperCase()}`)).toBeVisible()
  await expect(page.getByText('এখনও নিবন্ধিত নয়।')).toHaveCount(0)
  // a driving licence application starts from what the profile already knows
  await page.goto(`${CITIZEN_URL}/citizen/apply`)
  // the card's button is named by its card
  await page.getByRole('button', { name: 'ড্রাইভিং লাইসেন্স' }).click()
  const personal = page.getByRole('form', { name: 'ব্যক্তিগত তথ্য' })
  await expect(personal.getByLabel('নাম (বাংলা)')).toHaveValue(name, { timeout: 30_000 })
  await expect(personal.getByText('সংরক্ষিত হয়নি')).toBeVisible()
})

/** The document collection code from its own e-mail (not any six digits: an application number
 * ends in six digits too). */
async function handoverCode(email: string): Promise<string> {
  let code = ''
  await expect
    .poll(
      async () => {
        const list = (await (
          await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${email}`)}`)
        ).json()) as { messages: { ID: string }[] }
        for (const m of list.messages) {
          const full = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as {
            Text: string
          }
          const hit = /(?:নথি গ্রহণের কোড|collection code is) (\d{6})/.exec(full.Text)
          if (hit?.[1]) {
            code = hit[1]
            return code
          }
        }
        return ''
      },
      { timeout: 60_000, intervals: [1000] },
    )
    .not.toBe('')
  return code
}
