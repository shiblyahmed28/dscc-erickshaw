import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import {
  apiJson,
  banglaTag,
  CITIZEN_URL,
  deleteKeycloakUser,
  findKeycloakUserId,
  MAILPIT,
  OFFICER_URL,
  pickE2eArea,
  registerCitizen,
  totp,
  KEYCLOAK_PAGE,
  OFFICER_APP,
} from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'
import { makePng } from './images'

// X5.2: a manufacturer from the application to its own portal login. A citizen applies and pays,
// an officer verifies, the committee approves the papers, visits and tests the model, the chair
// approves with a quota, the fee is paid, the issuer issues, and the new company login (set up
// from the e-mailed link, with TOTP) adds a chassis with its part numbers. All data is invented; each run adds rows.

const EMPTY = { cookies: [], origins: [] }
const PNG = makePng(800, 600).toString('base64')
const QUOTA = 25

/** The model on the forms (the name and the speedometer are added per application). */
const MODEL_FORM = {
  length_mm: 2800,
  width_mm: 1100,
  height_mm: 1750,
  wheelbase_mm: 1900,
  weight_kg: '210',
  seats: 2,
  motor_make: 'Walton',
  motor_model: 'BLDC-1000',
  motor_power_w: 1000,
  controller: 'KLS-4812',
  battery_type: 'LITHIUM_ION',
  battery_voltage_v: '48',
  battery_capacity_ah: '60',
  charger: '48V 10A',
  brakes: 'সামনে ড্রাম, পেছনে ডিস্ক',
  lights: 'হেডলাইট, ব্রেক লাইট, ইন্ডিকেটর',
  horn_db: '35',
  speed_limiter_kmh: '25',
}

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

const rows = <T>(data: T[] | { results: T[] }): T[] => (Array.isArray(data) ? data : data.results)

/** Fills every item of a new checklist run so it passes, signs it, and returns the result. */
async function passRun(page: Page, application: string, kind: string): Promise<string> {
  const run = await call<Run>(page, 'POST', '/licensing/checklist-runs/', { application, kind })
  const answers: Record<string, unknown>[] = []
  for (const section of run.template.sections)
    for (const item of section.items) {
      const key = `${section.code}.${item.code}`
      const limit = run.limits[key]
      answers.push({
        item: key,
        ...(item.item_type === 'YES_NO' ? { yes: true } : {}),
        ...(item.item_type === 'NUMBER'
          ? { number: item.target_value ?? limit?.max ?? limit?.min }
          : {}),
        ...(item.item_type === 'TEXT' ? { text: 'ঠিক আছে' } : {}),
        ...(item.photo_required
          ? { photo: await upload(page, '/core/files/', 'CHECKLIST_PHOTO') }
          : {}),
      })
    }
  await call(page, 'PUT', `/licensing/checklist-runs/${run.id}/answers/`, { answers })
  return (await call(page, 'POST', `/licensing/checklist-runs/${run.id}/sign/`)).result as string
}

/** The newest committee round of an application. */
async function latestRoundOf(page: Page, application: string): Promise<Row> {
  const all = rows(
    await call<Row[] | { results: Row[] }>(
      page,
      'GET',
      `/licensing/committee-rounds/?application=${application}`,
    ),
  )
  return all.sort((a, b) => Number(b.number) - Number(a.number))[0] as Row
}

/** The chair votes and decides a round: approved, with the quota. */
async function approveRound(page: Page, round: Row, quota: number): Promise<void> {
  await call(page, 'POST', `/licensing/committee-rounds/${round.id}/vote/`, { choice: 'APPROVE' })
  await call(page, 'POST', `/licensing/committee-rounds/${round.id}/decide/`, {
    decision: 'APPROVE',
    quota,
  })
}

async function upload(page: Page, endpoint: string, purpose: string): Promise<string> {
  return page.evaluate(
    async ({ endpoint, purpose, b64 }) => {
      const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
      const token = key
        ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string })
            .access_token
        : ''
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
      const form = new FormData()
      form.append('file', new Blob([bytes], { type: 'image/png' }), 'paper.png')
      form.append('purpose', purpose)
      const res = await fetch(`/api/v1${endpoint}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      })
      if (!res.ok) throw new Error(`upload ${purpose}: ${res.status}`)
      return ((await res.json()) as { id: string }).id
    },
    { endpoint, purpose, b64: PNG },
  )
}

const day = (offset: number) =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
    new Date(Date.now() + offset * 86_400_000),
  )

/** The set-up link Keycloak e-mails to a new company login. */
async function setupLink(email: string): Promise<string> {
  let link = ''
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
          link = /(http\S+action-token\S+)/.exec(full.Text)?.[1] ?? link
        }
        return link
      },
      { timeout: 60_000, intervals: [1000] },
    )
    .not.toBe('')
  return link
}

type Review = {
  documents: { id: string; status: string }[]
  task: { id: string } | null
  state: string
  invoices: { id: string; status: string }[]
}

type Run = {
  id: string
  template: {
    sections: {
      code: string
      items: {
        code: string
        item_type: string
        target_value: string | null
        photo_required: boolean
      }[]
    }[]
  }
  limits: Record<string, { min: string | null; max: string | null }>
}

let cleanup: (() => Promise<void>) | undefined

test.afterEach(async () => {
  const info = test.info()
  const run = cleanup
  cleanup = undefined
  if (!run) return
  info.setTimeout(info.timeout + 120_000)
  await run()
})

test('manufacturer: apply, committee, visit and test, fee, issue; the company login adds a chassis', async ({
  page,
  browser,
}) => {
  test.setTimeout(420_000)
  const tag = randomBytes(3).toString('hex')
  const companyEmail = `maker.${tag}@example.com`
  const modelName = `Padma Rider ${tag}`

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  // every page: retired committees of earlier runs push the active model committee off the first
  const committees: Row[] = []
  for (let n = 1; ; n += 1) {
    const data = await call<{ results: Row[]; count: number }>(
      page,
      'GET',
      `/licensing/committees/?page_size=100&page=${n}`,
    )
    committees.push(...data.results)
    if (committees.length >= data.count) break
  }
  const { me, grants } = await grantRoles(page, [
    'licence_verification_officer',
    'committee_chair',
    'dl_examiner', // appointments and checklists
    'licence_issuer',
    'officer', // verifies the company's chassis
    'cro', // approves it
  ])
  let committeeId = ''
  let modelCommitteeId = ''
  // X18 G-008: only one committee of a purpose may be active, and a seeded database has them. The
  // spec retires them for its run and puts them back (with their seats: retiring ends the seats
  // and reactivating seats nobody, B-008) in `finally`, as licensing.spec does. A committee that
  // cannot be retired (an open round) fails the spec loudly.
  const retiredBefore: string[] = []
  const seatsBefore = new Map<string, { user_id: string; role: string }[]>()
  const citizenContext = await browser.newContext({ storageState: EMPTY })
  // a timeout ends the test body where it stands: the clean-up runs in `afterEach` (G-016)
  cleanup = async () => {
    await citizenContext.close()
    await page.goto('/officer/')
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    // a committee with an open vote cannot be retired, so a cut-off run's votes are closed first
    const own = [committeeId, modelCommitteeId].filter(Boolean)
    const open = rows(
      await call<Row[] | { results: Row[] }>(
        page,
        'GET',
        '/licensing/committee-rounds/?status=OPEN',
      ),
    ).filter((r) => own.includes(String((r.committee as Row | undefined)?.id ?? r.committee)))
    for (const round of open) {
      const end = { remarks: 'e2e clean-up of a run that was cut off' }
      await apiJson(page, 'POST', `/licensing/committee-rounds/${round.id}/vote/`, {
        ...end,
        choice: 'REJECT',
      })
      await apiJson(page, 'POST', `/licensing/committee-rounds/${round.id}/decide/`, {
        ...end,
        decision: 'REJECT',
      })
    }
    for (const id of own)
      await apiJson(page, 'PATCH', `/licensing/committees/${id}/`, { is_active: false })
    for (const id of retiredBefore) {
      const on = await apiJson(page, 'PATCH', `/licensing/committees/${id}/`, { is_active: true })
      expect(on.status, `cannot reactivate a committee: ${JSON.stringify(on.data)}`).toBeLessThan(
        300,
      )
      for (const seat of seatsBefore.get(id) ?? []) {
        const back = await apiJson(page, 'POST', `/licensing/committees/${id}/members/`, {
          user: seat.user_id,
          role: seat.role,
        })
        expect(back.status, `cannot seat them again: ${JSON.stringify(back.data)}`).toBeLessThan(
          300,
        )
      }
    }
    await revokeRoles(page, me, grants)
    await deleteKeycloakUser(await findKeycloakUserId(companyEmail))
  }
  for (const c of committees.filter(
    (x) => ['MANUFACTURER', 'MODEL'].includes(String(x.purpose)) && x.is_active,
  )) {
    const off = await apiJson(page, 'PATCH', `/licensing/committees/${c.id}/`, {
      is_active: false,
    })
    expect(
      off.status,
      `cannot retire the active ${c.purpose} committee: ${JSON.stringify(off.data)}`,
    ).toBeLessThan(300)
    retiredBefore.push(String(c.id))
    seatsBefore.set(
      String(c.id),
      ((c.members ?? []) as { user_id: string; role: string }[]).map((m) => ({
        user_id: m.user_id,
        role: m.role,
      })),
    )
  }
  committeeId = (
    await call(page, 'POST', '/licensing/committees/', {
      name_bn: `প্রস্তুতকারক কমিটি ${banglaTag(tag)}`,
      name_en: `Manufacturer committee ${tag}`,
      purpose: 'MANUFACTURER',
    })
  ).id
  await call(page, 'POST', `/licensing/committees/${committeeId}/members/`, {
    user: me,
    role: 'CHAIR',
  })
  // X10.3 workflow 7: model approvals and quota increases go to the model committee
  modelCommitteeId = (
    await call(page, 'POST', '/licensing/committees/', {
      name_bn: `মডেল কমিটি ${banglaTag(tag)}`,
      name_en: `Model committee ${tag}`,
      purpose: 'MODEL',
    })
  ).id
  await call(page, 'POST', `/licensing/committees/${modelCommitteeId}/members/`, {
    user: me,
    role: 'CHAIR',
  })
  const speedometer = await call(page, 'POST', '/manufacturing/speedometers/', {
    maker: 'মেঘনা ইনস্ট্রুমেন্টস',
    model_name: `MSI-${tag}`,
    buet_approval_no: `BUET/ME/${tag}`,
    buet_approved_on: day(-30),
    valid_until: day(300),
    certificate: await upload(page, '/core/files/', 'SPEEDOMETER_CERT'),
  })

  // ---- the applicant
  const citizen = await citizenContext.newPage()
  const name = `পরীক্ষা উৎপাদক ${banglaTag(tag)}`
  await registerCitizen(citizen, `x52.${tag}@example.com`, name)
  await citizen.goto(`${CITIZEN_URL}/citizen/profile`)
  await citizen.getByLabel('এনআইডি নম্বর').fill(String(randomInt(6_000_000_000, 7_999_999_999)))
  await citizen.getByRole('button', { name: 'এগিয়ে যান' }).click()
  await citizen.getByLabel('নাম (বাংলা)').fill(name)
  await citizen.getByLabel('জন্ম তারিখ').fill('1984-07-21')
  await citizen.getByLabel('লিঙ্গ').selectOption('MALE')
  await pickE2eArea(citizen)
  await citizen.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
  await expect(citizen).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })

  type Mine = {
    id: string
    state: string
    invoices: { id: string; status: string }[]
    required_documents: { key: string; required: boolean }[]
    company_login: string
  }
  const made = await call<Mine>(citizen, 'POST', '/citizen/licence-applications/', {
    type: 'MANUFACTURER_LICENCE',
  })
  const appId = made.id
  const mine = () => call<Mine>(citizen, 'GET', `/citizen/licence-applications/${appId}/`)
  const payOpen = async () => {
    const open = (await mine()).invoices.find((i) => i.status === 'UNPAID')
    expect(open, 'an unpaid invoice').toBeTruthy()
    await call(page, 'POST', `/finance/invoices/${open?.id}/mock-pay/`)
  }
  await payOpen()
  await call(citizen, 'PUT', `/citizen/licence-applications/${appId}/form/`, {
    sections: {
      company: {
        name_bn: `পদ্মা ই-ভেহিকল ${banglaTag(tag)}`,
        name_en: `Padma E-Vehicle ${tag}`,
        trade_licence_no: `TRAD/DSCC/${tag}`,
        tin_no: '512874369021',
        bin_no: '003251478-0203',
        rjsc_no: `C-${tag}/2024`,
        address: '৪২ নবাবপুর রোড, ঢাকা ১১০০',
        factory_address: 'প্লট ১৮, শ্যামপুর শিল্প এলাকা, ঢাকা ১২০৪',
        factory_lat: 23.6851,
        factory_lon: 90.4395,
        contact_name: 'তানভীর আহসান',
        contact_mobile: '01712458790',
        contact_email: companyEmail,
      },
      owners: { people: [{ name: 'সাবরিনা হক', nid: '6012458793', mobile: '01819001245' }] },
      model: {
        ...MODEL_FORM,
        model_name: modelName,
        speedometer_id: speedometer.id,
      },
    },
  })
  for (const doc of (await mine()).required_documents.filter((d) => d.required)) {
    await call(citizen, 'POST', `/citizen/licence-applications/${appId}/documents/`, {
      documents: { [doc.key]: [await upload(citizen, '/citizen/files/', 'APPLICATION_DOC')] },
    })
  }
  await call(citizen, 'POST', `/citizen/licence-applications/${appId}/submit/`)

  // ---- DSCC verification
  const review = () => call<Review>(page, 'GET', `/workflow/licence-applications/${appId}/`)
  const submitted = await review()
  for (const doc of submitted.documents)
    await call(page, 'POST', `/workflow/applications/${appId}/documents/${doc.id}/verify/`, {
      status: 'VERIFIED',
      remarks: '',
    })
  await call(page, 'POST', `/workflow/approval-tasks/${(await review()).task?.id}/approve/`, {
    comment: 'ঠিক আছে',
  })

  // ---- the documents round
  const latestRound = async () => {
    const all = rows(
      await call<Row[] | { results: Row[] }>(
        page,
        'GET',
        `/licensing/committee-rounds/?application=${appId}`,
      ),
    )
    return all.sort((a, b) => Number(b.number) - Number(a.number))[0] as Row
  }
  const documentsRound = await latestRound()
  expect(documentsRound.purpose).toBe('DOCUMENTS')
  for (const step of ['vote', 'decide'])
    await call(
      page,
      'POST',
      `/licensing/committee-rounds/${documentsRound.id}/${step}/`,
      step === 'vote' ? { choice: 'APPROVE' } : { decision: 'APPROVE' },
    )

  // ---- the factory visit and the model test
  const visit = await call(page, 'POST', '/licensing/appointments/', {
    application: appId,
    purpose: 'FACTORY_VISIT',
    date: day(0),
    location: 'শ্যামপুর কারখানা',
  })
  expect((await review()).state).toBe('VISIT_SCHEDULED')
  await call(page, 'POST', `/licensing/appointments/${visit.id}/outcome/`, { status: 'DONE' })
  for (const kind of ['FACTORY', 'MODEL_TEST'])
    expect(await passRun(page, appId, kind), kind).toBe('PASS')

  // ---- the post-visit round, on the committee page: the quota goes with the approval
  const post = await latestRound()
  expect(post.purpose).toBe('POST_VISIT')
  await call(page, 'POST', `/licensing/committee-rounds/${post.id}/vote/`, { choice: 'APPROVE' })
  await page.goto(`/officer/committee/rounds/${post.id}`)
  const decision = page.getByRole('region', { name: 'সভাপতির সিদ্ধান্ত' })
  await decision.getByRole('radio', { name: 'অনুমোদন' }).check()
  await decision.getByLabel('অনুমোদিত যানবাহনের সংখ্যা (কোটা)').fill(String(QUOTA))
  await decision.getByRole('button', { name: 'সিদ্ধান্ত দিন' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'নিশ্চিত করুন' }).click()
  await expect.poll(async () => (await mine()).state).toBe('LICENCE_FEE_DUE')

  // ---- the licence fee, then the issuer
  await payOpen()
  expect((await mine()).state).toBe('AWAITING_ISSUE')
  // issuing is not an approval task: "My approvals" lists what waits for it, with a way in
  await page.goto('/officer/approvals')
  const waiting = page.getByRole('region', { name: 'লাইসেন্স ইস্যুর অপেক্ষায়' })
  await expect(waiting.locator(`a[href$="/licence-applications/${appId}"]`)).toBeVisible({
    timeout: 30_000,
  })
  await page.goto(`/officer/licence-applications/${appId}`)
  await page.getByRole('button', { name: 'লাইসেন্স ইস্যু করুন' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'নিশ্চিত করুন' }).click()
  await expect.poll(async () => (await mine()).state, { timeout: 30_000 }).toBe('ISSUED')
  await citizen.goto(`${CITIZEN_URL}/citizen/licence-applications/${appId}`)
  await expect(citizen.getByText(/প্রতিষ্ঠানের লগইনের লিংক/)).toContainText(companyEmail)

  // ---- the company sets up its login from the e-mailed link and adds a chassis
  const password = `Pw-${randomBytes(6).toString('hex')}-Aa1`
  const setup = await browser.newContext({ storageState: EMPTY, baseURL: OFFICER_URL })
  const first = await setup.newPage()
  await first.goto(await setupLink(companyEmail))
  await first.locator('#kc-info-message a, #kc-content a').first().click()
  let secret = ''
  for (let step = 0; step < 2; step++) {
    await first.locator('#password-new, #mode-manual').first().waitFor()
    if (await first.locator('#password-new').isVisible()) {
      await first.locator('#password-new').fill(password)
      await first.locator('#password-confirm').fill(password)
      await first.locator('form#kc-passwd-update-form [type=submit]').click()
    } else {
      await first.locator('#mode-manual').click()
      secret = (await first.locator('#kc-totp-secret-key').innerText()).replace(/\s/g, '')
      await first.locator('#totp').fill(totp(secret))
      await first.locator('#userLabel').fill('e2e')
      await first.locator('#saveTOTPBtn').click()
    }
  }
  await expect(first.locator('#password-new, #totp')).toHaveCount(0)
  await setup.close()

  const maker = await browser.newContext({ storageState: EMPTY, baseURL: OFFICER_URL })
  const portal = await maker.newPage()
  await portal.goto('/officer/')
  await portal.waitForURL(KEYCLOAK_PAGE)
  await portal.locator('input[name=username]').fill(companyEmail)
  await portal.locator('input[name=password]').fill(password)
  await portal.locator('#kc-login').click()
  await expect(portal.locator('input[name=otp]')).toBeVisible({ timeout: 15_000 })
  // the next 30 s window: Keycloak refuses a code it has already seen
  await portal.waitForTimeout(31_000)
  await portal.locator('input[name=otp]').fill(totp(secret))
  await portal.locator('#kc-login').click()
  await portal.waitForURL(OFFICER_APP)
  await expect(portal.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  // X5.4: a chassis comes with every part number and the plate photo, and takes a quota place
  const chassis = await call(portal, 'POST', '/fleet/portal/chassis/', {
    chassis_no: `X52CH${tag.toUpperCase()}`,
    motor_no: `X52MT${tag.toUpperCase()}`,
    model: modelName,
    controller_no: `X54CT${tag.toUpperCase()}`,
    speedometer_no: `X54SP${tag.toUpperCase()}`,
    // everything a chassis needs before it can be submitted to DSCC
    manufacture_year: 2026,
    colour: 'সবুজ',
    body_type: 'open',
    length_mm: 2700,
    width_mm: 1000,
    height_mm: 1750,
    speed_limiter_kmh: 20,
    horn_db: 30,
    speedometer_fitted: true,
    battery: {
      type: 'LITHIUM_ION',
      count: 1,
      serial_no: `X54BT${tag.toUpperCase()}`,
      capacity_ah: 100,
      voltage_v: 48,
      brand: 'রহিমআফরোজ',
      weight_kg: 30,
    },
    plate_photo: await upload(portal, '/core/files/', 'VEHICLE_PHOTO'),
  })
  expect(chassis.id).toBeTruthy()
  const { models } = await call<{
    models: { model_name: string; licence: { quota_used: number } }[]
  }>(portal, 'GET', '/manufacturing/portal/applications/overview/')
  expect(models.find((m) => m.model_name === modelName)?.licence.quota_used).toBe(1)

  // ---- the chain to the citizen: DSCC verifies and approves the chassis, the company records
  // the sale, and only the sale code opens the chassis to the buyer
  const chassisId = String(chassis.id)
  for (const view of ['FRONT', 'BACK', 'LEFT', 'RIGHT'])
    await call(portal, 'POST', `/fleet/portal/chassis/${chassisId}/photos/`, {
      view,
      file: await upload(portal, '/core/files/', 'VEHICLE_PHOTO'),
    })
  await call(portal, 'POST', '/fleet/portal/chassis/submit/', { chassis: [chassisId] })
  await call(page, 'POST', '/fleet/chassis-review/verify/', {
    decision: 'VERIFIED',
    chassis: [chassisId],
  })
  await call(page, 'POST', '/fleet/chassis-review/decide/', {
    approve: true,
    chassis: [chassisId],
  })
  const sale = await call<{ sale_code: string }>(
    portal,
    'POST',
    `/fleet/portal/chassis/${chassisId}/sale/`,
    {
      method: 'CODE',
      dealer_name: 'পদ্মা ডিলার',
      sold_on: day(0),
      invoice_no: `INV-${tag}`,
    },
  )
  expect(sale.sale_code).toBeTruthy()
  const claim = (saleCode: string) =>
    call<{ found: boolean }>(citizen, 'POST', '/citizen/chassis/', {
      chassis_no: `X52CH${tag.toUpperCase()}`,
      sale_code: saleCode,
    })
  expect((await claim('WRONG-CODE')).found).toBe(false)
  expect((await claim(sale.sale_code)).found).toBe(true)

  // ---- X5.3: the company asks for a larger quota from its portal, pays, fills, submits
  await portal.goto('/officer/manufacturer/models')
  const card = portal.getByTestId('model').filter({ hasText: modelName })
  await card.getByRole('button', { name: 'কোটা বাড়ানোর আবেদন' }).click()
  await portal.waitForURL(/\/officer\/manufacturer\/applications\//)
  const increase = portal.url().split('/').pop() ?? ''
  const own = `/manufacturing/portal/applications/${increase}/`
  type Own = {
    state: string
    invoices: { id: string; status: string }[]
    required_documents: { key: string; required: boolean }[]
  }
  await expect(portal.getByRole('button', { name: /দিয়ে পরিশোধ করুন/ }).first()).toBeVisible()
  const fee = (await call<Own>(portal, 'GET', own)).invoices.find((i) => i.status === 'UNPAID')
  await call(page, 'POST', `/finance/invoices/${fee?.id}/mock-pay/`)
  await portal.reload()
  await portal.getByLabel('যতগুলো যানের কোটা চাওয়া হচ্ছে').fill('10')
  await portal.getByRole('button', { name: 'এই অংশ সংরক্ষণ করুন' }).click()
  await expect
    .poll(async () => Object.keys((await call<{ sections: Row }>(portal, 'GET', own)).sections))
    .toContain('quota')
  for (const doc of (await call<Own>(portal, 'GET', own)).required_documents.filter(
    (d) => d.required,
  ))
    await call(portal, 'POST', `${own}documents/`, {
      documents: { [doc.key]: [await upload(portal, '/core/files/', 'APPLICATION_DOC')] },
    })
  await portal.reload()
  await portal.getByRole('button', { name: 'আবেদন জমা দিন' }).click()
  await expect
    .poll(async () => (await call<Own>(portal, 'GET', own)).state)
    .toBe('UNDER_VERIFICATION')

  // ---- X10.3 workflow 7: DSCC verifies the increase and the model committee approves it
  const verifyAndPass = async (id: string) => {
    const review = () => call<Review>(page, 'GET', `/workflow/licence-applications/${id}/`)
    for (const doc of (await review()).documents)
      await call(page, 'POST', `/workflow/applications/${id}/documents/${doc.id}/verify/`, {
        status: 'VERIFIED',
        remarks: '',
      })
    await call(page, 'POST', `/workflow/approval-tasks/${(await review()).task?.id}/approve/`, {
      comment: 'ঠিক আছে',
    })
    await expect
      .poll(async () => (await review()).state, { timeout: 30_000 })
      .toBe('UNDER_COMMITTEE_REVIEW')
  }
  const quotaOf = async (model: string) => {
    const { models: all } = await call<{
      models: { model_name: string; licence: { quota_total: number } }[]
    }>(portal, 'GET', '/manufacturing/portal/applications/overview/')
    return all.find((m) => m.model_name === model)?.licence.quota_total
  }
  await verifyAndPass(increase)
  const increaseRound = await latestRoundOf(page, increase)
  // a quota increase needs no model test unless the committee asks for one
  await approveRound(page, increaseRound, 10)
  await expect
    .poll(async () => (await call<Own>(portal, 'GET', own)).state, { timeout: 30_000 })
    .toBe('ISSUED')
  expect(await quotaOf(modelName), 'the larger quota is added').toBe(QUOTA + 10)

  // ---- X10.3 workflow 7: a second model is applied for, tested and approved
  const secondModel = `Meghna Cruiser ${tag}`
  const started = await call<{ id: string }>(
    portal,
    'POST',
    '/manufacturing/portal/applications/',
    {
      kind: 'NEW_MODEL',
    },
  )
  const second = `/manufacturing/portal/applications/${started.id}/`
  const secondFee = (await call<Own>(portal, 'GET', second)).invoices.find(
    (i) => i.status === 'UNPAID',
  )
  await call(page, 'POST', `/finance/invoices/${secondFee?.id}/mock-pay/`)
  await call(portal, 'PUT', `${second}form/`, {
    sections: {
      model: { ...MODEL_FORM, model_name: secondModel, speedometer_id: speedometer.id },
    },
  })
  for (const doc of (await call<Own>(portal, 'GET', second)).required_documents.filter(
    (d) => d.required,
  ))
    await call(portal, 'POST', `${second}documents/`, {
      documents: { [doc.key]: [await upload(portal, '/core/files/', 'APPLICATION_DOC')] },
    })
  await call(portal, 'POST', `${second}submit/`)
  await verifyAndPass(started.id)
  expect((await latestRoundOf(page, started.id)).purpose).toBe('MODEL')
  expect(await passRun(page, started.id, 'MODEL_TEST'), 'the model test').toBe('PASS')
  await approveRound(page, await latestRoundOf(page, started.id), 15)
  await expect
    .poll(async () => (await call<Own>(portal, 'GET', second)).state, { timeout: 30_000 })
    .toBe('ISSUED')
  expect(await quotaOf(secondModel), 'the new model has its own quota').toBe(15)
  await portal.goto('/officer/manufacturer/models')
  await expect(portal.getByTestId('model').filter({ hasText: secondModel })).toBeVisible()
  await maker.close()
})
