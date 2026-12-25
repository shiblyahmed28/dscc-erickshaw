import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Browser, type Page } from '@playwright/test'
import { apiJson, CITIZEN_URL, E2E_POLICE, loginAsOfficer } from '../helpers'
import { makePng } from '../images'
import {
  approveTask,
  confirmBooking,
  grantRoles,
  issueViaApi,
  makeDriver,
  passInspection,
  payStageInvoice,
  revokeRoles,
  signInCounterOwner,
  submitCounterApplication,
  verifyDocuments,
  waitForState,
} from '../workflow-helpers'

// X11, workflow 3 (the part registration-services.spec.ts leaves out): on one registered
// e-rickshaw the counter adds a night driver and corrects the owner's name from the vehicle page,
// and the owner renews the yearly fitness in the portal, up to the new certificate.

type App = { id: string; no: string }
const WINDOW = 'FITNESS_RENEWAL_REMINDER_DAYS'

async function call<T>(page: Page, method: string, url: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, url, body)
  expect(res.status, `${method} ${url}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

/** Sends the open service dialog and returns the request it made. */
async function sendRequest(page: Page): Promise<App> {
  const [response] = await Promise.all([
    page.waitForResponse(
      (r) => r.url().includes('/service-requests/') && r.request().method() === 'POST',
    ),
    page.getByRole('dialog').getByRole('button', { name: 'অনুরোধ জমা দিন' }).click(),
  ])
  const body = (await response.json()) as { id: string; application_no: string }
  expect(response.ok(), JSON.stringify(body)).toBe(true)
  await expect(page.getByRole('dialog')).toBeHidden()
  return { id: body.id, no: body.application_no }
}

/** The fee, then DSCC's check: the change is applied. */
async function completeRequest(page: Page, app: App): Promise<void> {
  await payStageInvoice(page, app)
  await waitForState(page, app.id, 'UNDER_DSCC_VERIFICATION')
  await verifyDocuments(page, app.id)
  await approveTask(page, app.no, 'officer')
}

/** Runs ``work`` with the renewal window opened by the Police administrator, then closes it. */
async function withRenewalWindowOpen(browser: Browser, work: () => Promise<void>): Promise<void> {
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    const police = await context.newPage()
    await loginAsOfficer(police, '/officer/', E2E_POLICE)
    const { settings } = await call<{ settings: { key: string; value: unknown }[] }>(
      police,
      'GET',
      '/core/settings/',
    )
    const before = settings.find((s) => s.key === WINDOW)?.value as number[]
    expect(before, 'the Police administrator sees the setting').toBeTruthy()
    const put = (value: number[]) =>
      call(police, 'POST', `/core/settings/${WINDOW}/versions/`, { value, reason: 'e2e: renewal' })
    try {
      await put([400, ...before.filter((d) => d < 400)])
      await work()
    } finally {
      await put(before)
    }
  } finally {
    await context.close()
  }
}

test('a night driver, a corrected owner name and the yearly fitness renewal', async ({
  page,
  browser,
}) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator', 'officer', 'cro'])
  try {
    const app = await submitCounterApplication(page, tag)
    const registrationId = await issueViaApi(page, app)
    const { vehicle_id: vehicleId } = await call<{ vehicle_id: string }>(
      page,
      'GET',
      `/fleet/registrations/${registrationId}/`,
    )
    type Profile = {
      owner: { name_en: string }
      drivers: { person_id: string; shift: string }[]
    }
    const profile = () => call<Profile>(page, 'GET', `/fleet/vehicles/${vehicleId}/profile/`)

    // ---- 1. a driver for the night shift
    const driverId = await makeDriver(page, {
      nid: `${randomInt(1_000_000_000, 9_999_999_999)}`,
      name_bn: 'পরীক্ষা রাতের চালক',
      name_en: `E2E Night ${tag}`,
    })
    await page.goto(`/officer/vehicles/${vehicleId}`)
    await page.getByRole('button', { name: 'চালক পরিবর্তন' }).click({ timeout: 30_000 })
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('নতুন চালক খুঁজুন').first().fill(`E2E Night ${tag}`)
    await dialog.getByRole('button', { name: /পরীক্ষা রাতের চালক/ }).click()
    await dialog.getByLabel('শিফট').selectOption('NIGHT')
    const driverChange = await sendRequest(page)
    expect((await profile()).drivers, 'nothing changes before the check').toHaveLength(1)
    await completeRequest(page, driverChange)
    await expect
      .poll(async () => (await profile()).drivers.map((d) => `${d.person_id} ${d.shift}`), {
        timeout: 90_000,
        intervals: [1000],
      })
      .toContain(`${driverId} NIGHT`)

    // ---- 2. the owner's name, with its proof
    const newName = `E5 OWNER RENAMED ${tag}`
    await page.goto(`/officer/vehicles/${vehicleId}`)
    await page.getByRole('button', { name: 'মালিকের তথ্য পরিবর্তন' }).click({ timeout: 30_000 })
    await dialog.getByLabel('নাম (ইংরেজি)').fill(newName)
    const send = dialog.getByRole('button', { name: 'অনুরোধ জমা দিন' })
    await expect(send, 'a new name needs its proof').toBeDisabled()
    await dialog.locator('input[type=file]').first().setInputFiles({
      name: 'proof.png',
      mimeType: 'image/png',
      buffer: makePng(),
    })
    await expect(send).toBeEnabled({ timeout: 30_000 })
    const ownerChange = await sendRequest(page)
    await completeRequest(page, ownerChange)
    await expect
      .poll(async () => (await profile()).owner.name_en, { timeout: 90_000, intervals: [1000] })
      .toBe(newName)

    // ---- 3. the renewal, started by the owner
    type Status = { valid_until: string; state: string; open_application: unknown }
    const fitness = () =>
      call<Status>(page, 'GET', `/fleet/registrations/${registrationId}/fitness-renewal/`)
    const before = await fitness()
    const owner = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    try {
      const portal = await owner.newPage()
      await signInCounterOwner(portal, app)
      let renewal: App = { id: '', no: '' }
      await withRenewalWindowOpen(browser, async () => {
        await portal.goto(`${CITIZEN_URL}/citizen/vehicles`)
        const [made] = await Promise.all([
          portal.waitForResponse(
            (r) => r.url().includes('/fitness-renewal/') && r.request().method() === 'POST',
          ),
          portal.getByRole('button', { name: 'ফিটনেস নবায়ন করুন' }).click({ timeout: 30_000 }),
        ])
        const body = (await made.json()) as { id: string; application_no: string }
        expect(made.ok(), JSON.stringify(body)).toBe(true)
        renewal = { id: body.id, no: body.application_no }
      })
      expect(renewal.no).toMatch(/^FTR-/)
      await payStageInvoice(page, renewal)
      const tomorrow = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
        Date.now() + 86_400_000,
      )
      await call(portal, 'POST', `/citizen/applications/${renewal.id}/booking/`, {
        dates: [tomorrow],
      })
      await confirmBooking(page, renewal)
      await waitForState(page, renewal.id, 'INSPECTION_SCHEDULED')
      await passInspection(page, renewal)
      await waitForState(page, renewal.id, 'COLLECTED')
    } finally {
      await owner.close()
    }
    const after = await fitness()
    expect(after.open_application, 'the renewal is finished').toBeNull()
    expect(after.state).toBe('VALID')
    expect(after.valid_until >= before.valid_until, 'the new certificate counts').toBe(true)
    const { results } = await call<{ results: { application_id?: string; kind: string }[] }>(
      page,
      'GET',
      `/compliance/inspections/?vehicle=${vehicleId}`,
    )
    expect(results.map((r) => r.kind)).toContain('ANNUAL')
  } finally {
    await revokeRoles(page, me, grants)
  }
})
