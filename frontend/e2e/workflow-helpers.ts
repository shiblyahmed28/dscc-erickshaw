import { randomInt } from 'node:crypto'
import { expect, type Browser, type Page } from '@playwright/test'
import {
  apiJson,
  CITIZEN_PASSWORD,
  CITIZEN_URL,
  MAILPIT,
  signInWithPassword,
  toInternational,
} from './helpers'
import { makePng } from './images'

// Shared by the approvals (E5) and fitness (E6) specs: a counter application submitted through the
// API, and temporary role grants for the e2e officer (who is `admin`, without approval rights).

const PNG_B64 = makePng(800, 600).toString('base64')
const SIGNATURE_B64 = makePng(400, 120).toString('base64')
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
type Id = { id: string }
const randomMobile = () => `017${String(randomInt(0, 99_999_999)).padStart(8, '0')}`
/** The owner's mobile of each application made here: the counter account's link goes to it. */
const ownerMobiles = new Map<string, string>()

/** The owner's mobile of an application made by ``submitCounterApplication`` (X10.3: the SMS log). */
export function ownerMobileOf(applicationId: string): string {
  return ownerMobiles.get(applicationId) ?? ''
}

export async function upload(page: Page, purpose: string, b64: string = PNG_B64): Promise<string> {
  return page.evaluate(
    async ({ purpose, b64 }) => {
      const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
      const token = key
        ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string })
            .access_token
        : ''
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
      const form = new FormData()
      form.append('file', new Blob([bytes], { type: 'image/png' }), 'doc.png')
      form.append('purpose', purpose)
      const res = await fetch('/api/v1/core/files/', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      })
      return ((await res.json()) as { id: string }).id
    },
    { purpose, b64 },
  )
}

export async function submitCounterApplication(
  page: Page,
  tag: string,
  ownerEmail?: string,
  ownerExtra: Record<string, unknown> = {},
  /** X16: a vehicle step of its own (a chassis typed by hand); the master chassis is then not made */
  vehicleStep?: Record<string, unknown>,
): Promise<{ id: string; no: string; chassis_id: string }> {
  // a mobile nobody else has: the owner then gets a counter account (W2.1) to book with
  const mobile = randomMobile()
  // W5.2: the form is bought first (cash at the counter), which issues the application number
  const draft = await apiJson(page, 'POST', '/workflow/drafts/', {
    type: 'NEW',
    basic: { name_bn: 'পরীক্ষা মালিক', name_en: `E5 Owner ${tag}`, mobile },
  })
  expect(draft.status).toBe(201)
  const id = (draft.data as Id).id
  const sold = await apiJson(page, 'POST', `/workflow/drafts/${id}/sell/`, {
    method: 'COUNTER',
    receipt_no: `R-${tag}`,
  })
  expect(sold.status).toBe(200)
  const zones = (await apiJson(page, 'GET', '/workflow/wizard/zones/')).data as Array<{
    id: string
  }>
  const chassis = vehicleStep ? { id: '' } : await makeChassis(page, tag)
  const garageId = await makeGarage(page)
  const items = [
    { key: 'nid_copy', file_id: await upload(page, 'APPLICATION_DOC') },
    { key: 'photo', file_id: await upload(page, 'APPLICATION_DOC') },
    { key: 'photo', file_id: await upload(page, 'APPLICATION_DOC') },
    { key: 'signature', file_id: await upload(page, 'APPLICATION_DOC', SIGNATURE_B64) },
    { key: 'signed_form', file_id: await upload(page, 'APPLICATION_DOC') },
  ]
  const steps: Record<string, unknown> = {
    owner: {
      mode: 'new',
      person: {
        nid: nid(),
        name_bn: 'পরীক্ষা মালিক',
        name_en: `E5 Owner ${tag}`,
        date_of_birth: '1988-03-12',
        gender: 'MALE',
        mobile,
        ...(ownerEmail ? { email: ownerEmail } : {}),
        ...ownerExtra,
      },
    },
    vehicle: vehicleStep ?? { mode: 'new', chassis_master_id: chassis.id, vehicle: {} },
    zone_garage: {
      op_zone_id: zones[0]?.id,
      garage: { mode: 'existing', garage_id: garageId },
    },
    drivers: { drivers: [{ shift: 'DAY', who: 'owner' }] },
    documents: { receipt_no: `R-${tag}`, items },
    declaration: { signed: true },
  }
  for (const [step, body] of Object.entries(steps)) {
    const r = await apiJson(page, 'PUT', `/workflow/drafts/${id}/steps/${step}/`, body)
    expect(r.status, step).toBe(200)
    expect((r.data as { errors: unknown[] }).errors, step).toEqual([])
  }
  const done = await apiJson(page, 'POST', `/workflow/drafts/${id}/submit/`)
  expect(done.status).toBe(200)
  ownerMobiles.set(id, mobile)
  return {
    id,
    no: (done.data as { application_no: string }).application_no,
    chassis_id: chassis.id,
  }
}

/** X2.2: a chassis in the approved master with a sale code: a vehicle is never typed in. Returns its
 * id and the chassis number as the officer's search shows it. Needs a signed-in DSCC officer. */
export async function makeChassis(
  page: Page,
  tag: string,
  label = 'E5',
  saleCode = `SALE-${tag.toUpperCase()}`,
): Promise<{ id: string; number: string; saleCode: string }> {
  const models = (await apiJson(page, 'GET', '/workflow/wizard/models/')).data as Array<{
    manufacturer: string
    model_name: string
    passenger_capacity: number
  }>
  const model = models[0]
  expect(model, 'an approved model exists').toBeTruthy()
  const made = await apiJson(page, 'POST', '/fleet/chassis/', {
    manufacturer: model?.manufacturer,
    chassis_no: `${label}-CH-${tag}`,
    motor_no: `${label}-MT-${tag}`,
    model: model?.model_name,
    seat_capacity: model?.passenger_capacity,
    sale_code: saleCode,
  })
  expect(made.status, JSON.stringify(made.data)).toBe(201)
  return { id: (made.data as { id: string }).id, number: `${label}-CH-${tag}`, saleCode }
}

/**
 * X7.3: a garage is created only by a licence (REVISION_X §2 item 6), so the e2e cannot make one
 * by hand any more — it picks one the seed already licensed. The picker holds the garages that
 * may be linked to: approved, active, with a live licence and a free place (REVISION_X §8.6).
 *
 * Returns the id of a garage with a free place.
 */
export async function makeGarage(page: Page): Promise<string> {
  const rows = (await apiJson(page, 'GET', '/workflow/wizard/garages/')).data as Array<{
    id: string
    free_places: number
    capacity: number
  }>
  const free = rows.find((g) => g.free_places > 0) ?? rows[0]
  expect(free, 'the seed has a licensed garage with a free place').toBeTruthy()
  return free?.id ?? ''
}

const POLICE_ROLES = new Set([
  'police_inspector',
  'police_countersigner',
  'police_operator',
  'police_viewer',
  'police_admin',
  'case_officer',
])

export async function grantRoles(
  page: Page,
  codes: string[],
): Promise<{ me: string; grants: string[] }> {
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const rolesData = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
  const grants: string[] = []
  for (const code of codes) {
    // W1.1: police roles cannot be given to a DSCC user (the database refuses them); the e2e
    // officer is a DSCC administrator, who may act on every approval task anyway (ADR-R-022)
    if (POLICE_ROLES.has(code)) continue
    const r = await apiJson(page, 'POST', `/iam/users/${me.id}/roles/`, {
      role_id: roles.find((x) => x.code === code)?.id,
      scope_type: 'ALL',
      scope_ids: [],
      valid_from: null,
      valid_to: null,
    })
    expect(r.status, code).toBe(201)
    grants.push((r.data as Id).id)
  }
  return { me: me.id, grants }
}

export async function revokeRoles(page: Page, me: string, grants: string[]): Promise<void> {
  for (const id of [...grants].reverse())
    await apiJson(page, 'DELETE', `/iam/users/${me}/roles/${id}/`)
}

/** Fills the open inspection form: every item passes; measured items get the given values. */
export async function fillInspection(
  page: Page,
  v: { horn: string; speed: string },
): Promise<void> {
  const items = page.locator('[data-testid^="item-"]')
  await expect(items.first()).toBeVisible({ timeout: 20_000 })
  const count = await items.count()
  for (let i = 0; i < count; i++) {
    const item = items.nth(i)
    const id = (await item.getAttribute('data-testid')) ?? ''
    await item.getByRole('button', { name: 'উত্তীর্ণ', exact: true }).click()
    const box = item.getByRole('textbox', { name: /পরিমাপকৃত মান/ })
    if (await box.count()) await box.fill(id === 'item-HORN' ? v.horn : v.speed)
  }
}

/** X5.4: "matches" for every part number the inspection asks about. */
export function partsMatch(inspection: unknown): Record<string, boolean> {
  const checks = (inspection as { serial_checks?: Array<{ key: string }> }).serial_checks ?? []
  return Object.fromEntries(checks.map((c) => [c.key, true]))
}

/**
 * The inspector's three checks (W6.2: documents, NID and chassis; a pass needs all three) and
 * the part numbers (X5.4: each one is answered).
 */
export async function tickInspectionChecks(page: Page): Promise<void> {
  for (const label of [
    'কাগজপত্র সঠিক ও আবেদনকারীর সঙ্গে মেলে',
    'এনআইডি আবেদনকারীর সঙ্গে মেলে',
    'যানের চেসিস ও মোটর নম্বর প্রস্তুতকারকের তথ্যের সঙ্গে মেলে',
  ]) {
    const box = page.getByRole('checkbox', { name: label })
    // each tick is saved on the server and shows once it is back, so a plain check() is too early
    await box.click()
    await expect(box).toBeChecked({ timeout: 15_000 })
  }
  const parts = page.locator('[data-testid^="part-"]')
  await expect(parts.first()).toBeVisible({ timeout: 15_000 })
  const count = await parts.count()
  for (let i = 0; i < count; i++) {
    const same = parts.nth(i).getByRole('button', { name: 'মিলেছে', exact: true })
    await same.click()
    await expect(same).toHaveAttribute('aria-pressed', 'true', { timeout: 15_000 })
  }
}

/** The fitness fee has to be paid before an inspection can be completed (P4.1): test payment. */
export async function payFitnessFee(
  page: Page,
  inspection: { fee?: { invoice_id: string } | null },
): Promise<void> {
  if (!inspection.fee) return
  const r = await apiJson(page, 'POST', `/finance/invoices/${inspection.fee.invoice_id}/mock-pay/`)
  expect(r.status, 'pay the fitness fee').toBe(200)
}

type TaskRow = { id: string; step: { role_code: string } }

/** The open task of ``role`` for an application, from the unclaimed tab of the inbox. */
export async function taskFor(page: Page, appNo: string, role: string): Promise<string> {
  const rows = (
    (await apiJson(page, 'GET', `/workflow/approval-tasks/?view=unclaimed&q=${appNo}&page_size=50`))
      .data as { results: TaskRow[] }
  ).results
  const task = rows.find((r) => r.step.role_code === role)
  expect(task, `an open ${role} task for ${appNo}`).toBeTruthy()
  return (task as TaskRow).id
}

type Detail = {
  state: string
  vehicle_id: string
  applicant_person_id: string
  documents: Array<{ id: string; file: string | null }>
}

export async function applicationDetail(page: Page, id: string): Promise<Detail> {
  return (await apiJson(page, 'GET', `/workflow/applications/${id}/`)).data as Detail
}

export async function waitForState(page: Page, id: string, state: string): Promise<void> {
  await expect
    .poll(async () => (await applicationDetail(page, id)).state, {
      timeout: 60_000,
      intervals: [1000],
    })
    .toBe(state)
}

/** Pays, by the mock channel, the open invoice of the payment stage the application waits at. */
export async function payStageInvoice(page: Page, app: { id: string; no: string }): Promise<void> {
  let invoiceId = ''
  await expect
    .poll(
      async () => {
        // the tracker names the invoice of the stage that is waiting (the invoice list can only
        // be searched by invoice number)
        const tracker = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/tracker/`))
          .data as { steps: Array<{ status: string; invoice_id?: string }> }
        invoiceId = tracker.steps.find((s) => s.status === 'ACTIVE')?.invoice_id ?? ''
        return invoiceId
      },
      { timeout: 30_000, intervals: [1000] },
    )
    .not.toBe('')
  const paid = await apiJson(page, 'POST', `/finance/invoices/${invoiceId}/mock-pay/`)
  expect(paid.status, JSON.stringify(paid.data)).toBe(200)
}

/** The set-password link of the counter account, from the mock SMS in Mailpit. */
async function counterLinkToken(mobile: string): Promise<string> {
  const query = encodeURIComponent(`subject:"SMS to ${toInternational(mobile)}"`)
  let token = ''
  await expect
    .poll(
      async () => {
        const list = (await (await fetch(`${MAILPIT}/api/v1/search?query=${query}`)).json()) as {
          messages: { ID: string }[]
        }
        for (const m of list.messages) {
          const full = (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as {
            Text: string
          }
          token = /token=([\w-]+)/.exec(full.Text)?.[1] ?? token
        }
        return token
      },
      { timeout: 60_000, intervals: [1000] },
    )
    .not.toBe('')
  return token
}

/**
 * Signs the counter applicant in on the citizen portal. `bookInspection` already made the
 * account usable (the set-password link of the counter account), and issuing the registration
 * links that account to the owner: the owner does **not** sign up again and link by NID.
 */
export async function signInCounterOwner(
  citizen: Page,
  app: { id: string; no: string },
): Promise<void> {
  const mobile = ownerMobiles.get(app.id)
  expect(mobile, 'the application was made by submitCounterApplication').toBeTruthy()
  await citizen.goto(`${CITIZEN_URL}/citizen/home`)
  await signInWithPassword(citizen, CITIZEN_PASSWORD, mobile)
}

/**
 * The inspection booking, the way a counter applicant does it: set the password from the link,
 * sign in on the citizen portal and propose tomorrow; then the police side confirms it.
 */
export async function bookInspection(page: Page, app: { id: string; no: string }): Promise<void> {
  const mobile = ownerMobiles.get(app.id)
  expect(mobile, 'the application was made by submitCounterApplication').toBeTruthy()
  const token = await counterLinkToken(mobile as string)
  const tomorrow = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
    Date.now() + 86_400_000,
  )
  const context = await (page.context().browser() as Browser).newContext({
    storageState: { cookies: [], origins: [] },
  })
  try {
    const citizen = await context.newPage()
    // the dev server once left a script of this page unanswered, so the app never started (X11):
    // open the page again when its form is not there. Nothing has been sent at this point.
    const password = citizen.getByLabel('পাসওয়ার্ড', { exact: true })
    await expect(async () => {
      await citizen.goto(`${CITIZEN_URL}/citizen/set-password?token=${token}`)
      await expect(password).toBeVisible({ timeout: 20_000 })
    }).toPass({ timeout: 60_000 })
    await password.fill(CITIZEN_PASSWORD)
    await citizen.getByLabel('পাসওয়ার্ডটি আবার লিখুন', { exact: true }).fill(CITIZEN_PASSWORD)
    const [saved] = await Promise.all([
      citizen.waitForResponse(
        (r) => r.url().includes('/public/citizen/set-password/') && r.request().method() === 'POST',
        { timeout: 30_000 },
      ),
      citizen.getByRole('button', { name: 'পাসওয়ার্ড সংরক্ষণ করুন' }).click(),
    ])
    // without this a refused request leaves the sign-in below waiting until the test times out
    expect(
      saved.ok(),
      `set-password answered ${saved.status()}; 429 is the sign-up limit (frontend/e2e/README.md)`,
    ).toBeTruthy()
    // Keycloak: the username is filled in; only the password is asked
    await signInWithPassword(citizen, CITIZEN_PASSWORD)
    const asked = await apiJson(citizen, 'POST', `/citizen/applications/${app.id}/booking/`, {
      dates: [tomorrow],
    })
    expect(asked.status, JSON.stringify(asked.data)).toBe(201)
  } finally {
    await context.close()
  }
  await confirmBooking(page, app)
}

/** The police side confirms the requested inspection booking of an application (a place of the
 * routed division, tomorrow at 10:00). */
export async function confirmBooking(page: Page, app: { id: string; no: string }): Promise<void> {
  const tomorrow = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
    Date.now() + 86_400_000,
  )
  const bookings = (await apiJson(page, 'GET', '/police/bookings/?status=REQUESTED&page_size=100'))
    .data as {
    results: Array<{ id: string; application: string; division: string }>
    count: number
  }
  const booking = bookings.results.find((b) => b.application === app.id)
  expect(booking, `a requested booking for ${app.no}`).toBeTruthy()
  const places = (await apiJson(page, 'GET', '/police/places/')).data as Array<{
    id: string
    division: string
    is_active: boolean
  }>
  const place = places.find((x) => x.division === booking?.division && x.is_active)
  expect(place, 'an inspection place in the routed division').toBeTruthy()
  const confirmed = await apiJson(page, 'POST', `/police/bookings/${booking?.id}/confirm/`, {
    place: place?.id,
    date: tomorrow,
    start_time: '10:00',
    end_time: '11:00',
  })
  expect(confirmed.status, JSON.stringify(confirmed.data)).toBe(200)
}

/** From a submitted application to an open inspection stage: fitness fee, then the booking. */
export async function reachInspection(
  page: Page,
  app: { id: string; no: string },
  { alreadyPaid = false }: { alreadyPaid?: boolean } = {},
): Promise<void> {
  if (!alreadyPaid) {
    await waitForState(page, app.id, 'FITNESS_FEE_DUE')
    await payStageInvoice(page, app)
  }
  await bookInspection(page, app)
  await waitForState(page, app.id, 'INSPECTION_SCHEDULED')
}

export async function approveTask(
  page: Page,
  appNo: string,
  role: string,
  body: Record<string, unknown> = {},
): Promise<void> {
  const task = await taskFor(page, appNo, role)
  const r = await apiJson(page, 'POST', `/workflow/approval-tasks/${task}/approve/`, body)
  expect(r.status, `${role}: ${JSON.stringify(r.data)}`).toBe(200)
}

/** DSCC verification: every uploaded document verified (needs the open verification task). */
export async function verifyDocuments(page: Page, id: string): Promise<void> {
  for (const d of (await applicationDetail(page, id)).documents.filter((x) => x.file)) {
    const r = await apiJson(
      page,
      'POST',
      `/workflow/applications/${id}/documents/${d.id}/verify/`,
      {
        status: 'VERIFIED',
      },
    )
    expect(r.status, 'verify document').toBe(200)
  }
}

/** DSCC approves the garage typed on the form: the final approval waits for it (X1.2). */
export async function approveGarage(page: Page, applicationId: string): Promise<void> {
  const detail = await apiJson(page, 'GET', `/workflow/applications/${applicationId}/`)
  const garage = (detail.data as { garage: { id: string; status: string } | null }).garage
  expect(garage, 'the application has a garage').not.toBeNull()
  if (!garage || garage.status === 'APPROVED') return
  const done = await apiJson(page, 'POST', `/geo/garages/${garage.id}/status/`, {
    status: 'APPROVED',
  })
  expect(done.status, JSON.stringify(done.data)).toBe(200)
}

/**
 * Walks a submitted NEW application through the W5–W7 chain (fitness fee, booking, a passing
 * inspection, countersign, registration fee, DSCC verification, final approval) and waits for the
 * registration. The e2e officer must hold the roles (see ``grantRoles``). Returns its id.
 */
export async function issueViaApi(page: Page, app: { id: string; no: string }): Promise<string> {
  await reachInspection(page, app)
  return issueFromInspection(page, app)
}

/**
 * From an open inspection stage (INSPECTION_SCHEDULED) to the registration: a passing inspection,
 * countersign, registration fee, DSCC verification and final approval. An online application
 * booked by its citizen joins the chain here (X10.3 workflow 1). Returns the registration id.
 */
export async function issueFromInspection(
  page: Page,
  app: { id: string; no: string },
): Promise<string> {
  await reachFinalApproval(page, app)
  await approveTask(page, app.no, 'cro', {
    comment: 'ok',
  })
  return waitForRegistration(page, app)
}

/** From an open inspection stage to the CRO's final approval (X12.5): the inspection, countersign,
 * registration fee, DSCC verification and the garage are done; the CRO task is the one left. */
export async function reachFinalApproval(
  page: Page,
  app: { id: string; no: string },
): Promise<void> {
  await reachRegistrationFee(page, app)
  await payStageInvoice(page, app)
  await waitForState(page, app.id, 'UNDER_DSCC_VERIFICATION')
  await verifyDocuments(page, app.id)
  await approveTask(page, app.no, 'officer')
  await waitForState(page, app.id, 'AWAITING_FINAL_APPROVAL')
  await approveGarage(page, app.id)
}

/** From an open inspection stage to the registration fee: a passing inspection and countersign. */
export async function reachRegistrationFee(
  page: Page,
  app: { id: string; no: string },
): Promise<void> {
  await passInspection(page, app)
  await waitForState(page, app.id, 'REGISTRATION_FEE_DUE')
}

/** A passing inspection and the Traffic countersign (of a registration or a yearly renewal). */
export async function passInspection(page: Page, app: { id: string; no: string }): Promise<void> {
  const { vehicle_id } = await applicationDetail(page, app.id)
  const started = (
    await apiJson(page, 'POST', '/compliance/inspections/', {
      vehicle: vehicle_id,
      kind: 'INITIAL',
      application_id: app.id,
    })
  ).data as { id: string; items: Array<{ code: string }> }
  const results = started.items.map((i) => ({
    item: i.code,
    passed: true,
    measured_value: i.code === 'HORN' ? 38 : i.code === 'SPEED_CONTROLLER' ? 24 : null,
  }))
  await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/results/`, { results })
  const ticked = await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/verification/`, {
    verification: { documents: true, nid: true, chassis: true },
    serial_matches: partsMatch(started),
  })
  expect(ticked.status, JSON.stringify(ticked.data)).toBe(200)
  const done = await apiJson(page, 'POST', `/compliance/inspections/${started.id}/complete/`)
  expect((done.data as { result: string }).result, JSON.stringify(done.data)).toBe('PASS')
  await approveTask(page, app.no, 'police_inspector')
  await waitForState(page, app.id, 'AWAITING_COUNTERSIGN')
  const certificate = (done.data as { certificate: { id: string } }).certificate
  const signed = await apiJson(
    page,
    'POST',
    `/compliance/certificates/${certificate.id}/countersign/`,
  )
  // There is one test officer, who both inspects and countersigns. The Police rule forbids that
  // by default, so the local development database needs the setting
  // COUNTERSIGN_SAME_OFFICER_ALLOWED on (see frontend/e2e/README.md). The two-officer rule itself
  // is tested by the backend (compliance/tests/test_w62.py).
  const hint =
    (signed.data as { code?: string }).code === 'COUNTERSIGN_SAME_OFFICER'
      ? 'turn the development setting COUNTERSIGN_SAME_OFFICER_ALLOWED on: frontend/e2e/README.md'
      : JSON.stringify(signed.data)
  expect(signed.status, hint).toBe(200)
  await approveTask(page, app.no, 'police_countersigner')
}

async function waitForRegistration(page: Page, app: { id: string; no: string }): Promise<string> {
  let id = ''
  await expect
    .poll(
      async () => {
        const r = (await apiJson(page, 'GET', `/fleet/registrations/?application=${app.id}`))
          .data as { results: Array<{ id: string }> }
        id = r.results[0]?.id ?? ''
        return id
      },
      { timeout: 90_000, intervals: [1000] },
    )
    .not.toBe('')
  return id
}

/** A person with a driver profile. ADR-X89: only a submitted driving licence application makes
 * one, so the counter enters and submits a learner permit application. Needs the
 * data_entry_operator role. */
export async function makeDriver(
  page: Page,
  applicant: { nid: string; name_bn: string; name_en: string },
): Promise<string> {
  const call = async <T>(method: string, path: string, body?: unknown): Promise<T> => {
    const res = await apiJson(page, method, path, body)
    expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
    return res.data as T
  }
  const person = {
    ...applicant,
    father_name: 'পরীক্ষা পিতা',
    mother_name: 'পরীক্ষা মাতা',
    mobile: '01712344521',
  }
  const made = await call<{ id: string }>('POST', '/driving/counter/applications/', {
    applicant: { ...person, date_of_birth: '1988-03-12' },
    sections: {
      personal: { ...person, email: '', blood_group: 'B+' },
      address: {
        address: '৪২ নবাবপুর রোড, ঢাকা ১১০০',
        ward: 'ওয়ার্ড ৩২',
        thana: 'পুরান ঢাকা',
        district: 'ঢাকা',
        post_code: '1100',
      },
    },
  })
  const { required_documents } = await call<{
    required_documents: { key: string; required: boolean }[]
  }>('GET', `/workflow/licence-applications/${made.id}/`)
  const documents: Record<string, string[]> = {}
  for (const doc of required_documents.filter((d) => d.required))
    documents[doc.key] = [await upload(page, 'APPLICATION_DOC')]
  await call('POST', `/driving/counter/applications/${made.id}/documents/`, { documents })
  await call('POST', `/driving/counter/applications/${made.id}/submit/`)
  const found = await call<{ id: string }>('POST', '/person/persons/lookup/', {
    nid: applicant.nid,
  })
  return found.id
}
