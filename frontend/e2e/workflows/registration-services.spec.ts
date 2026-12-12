import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson, banglaTag } from '../helpers'
import {
  applicationDetail,
  approveTask,
  grantRoles,
  issueViaApi,
  payStageInvoice,
  revokeRoles,
  submitCounterApplication,
  upload,
  verifyDocuments,
  waitForState,
} from '../workflow-helpers'

// X10.3 workflow 3: the services after the registration. A registered e-rickshaw is transferred to
// a new owner (the fee first, the consent verified, DSCC approves: the owner changes, the plate
// stays), then gets a duplicate plate (lost, with a GD number: the QR is replaced), and the
// fitness renewal answers that it is too early for a new certificate.

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

const nid = () => `${randomInt(1_000_000_000, 9_999_999_999)}`

/** Pays the request's fee when the chain starts with one (the tracker names its invoice). */
async function payIfDue(page: Page, app: { id: string; no: string }): Promise<void> {
  const tracker = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/tracker/`))
    .data as { steps: Array<{ status: string; invoice_id?: string }> }
  if (tracker.steps.some((s) => s.status === 'ACTIVE' && s.invoice_id)) {
    await payStageInvoice(page, app)
  }
}

test('a registered e-rickshaw is transferred, gets a duplicate plate and asks for its renewal', async ({
  page,
}) => {
  test.setTimeout(480_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['officer', 'cro'])
  try {
    const app = await submitCounterApplication(page, tag)
    const registrationId = await issueViaApi(page, app)
    const before = await call<{ qr_url: string; vehicle_id: string; plate_no_bn: string }>(
      page,
      'GET',
      `/fleet/registrations/${registrationId}/`,
    )

    // ---- 1. the transfer: a buyer, their consent, the fee, DSCC's check
    const buyerBn = banglaTag(`ক্রেতা ${tag}`)
    const buyer = await call<{ id: string }>(page, 'POST', '/person/persons/', {
      nid: nid(),
      name_bn: buyerBn,
      name_en: `E2E Buyer ${tag}`,
      date_of_birth: '1990-05-20',
      gender: 'FEMALE',
      mobile: `018${String(randomInt(0, 99_999_999)).padStart(8, '0')}`,
      as_owner: true,
    })
    const transfer = await call<{ id: string; application_no: string }>(
      page,
      'POST',
      `/fleet/registrations/${registrationId}/requests/`,
      {
        type: 'TRANSFER',
        new_owner_id: buyer.id,
        consent_file_id: await upload(page, 'APPLICATION_DOC'),
      },
    )
    const t = { id: transfer.id, no: transfer.application_no }
    await payIfDue(page, t)
    await waitForState(page, t.id, 'UNDER_DSCC_VERIFICATION')
    await verifyDocuments(page, t.id)
    await approveTask(page, t.no, 'officer')
    await expect
      .poll(async () => (await applicationDetail(page, t.id)).state, {
        timeout: 90_000,
        intervals: [1000],
      })
      .toBe('COLLECTED')
    const profile = await call<{ owner: { person_id: string } }>(
      page,
      'GET',
      `/fleet/vehicles/${before.vehicle_id}/profile/`,
    )
    expect(profile.owner.person_id, 'the buyer owns the vehicle now').toBe(buyer.id)
    const afterTransfer = await call<{ plate_no_bn: string }>(
      page,
      'GET',
      `/fleet/registrations/${registrationId}/`,
    )
    expect(afterTransfer.plate_no_bn, 'the plate stays with the vehicle').toBe(before.plate_no_bn)

    // ---- 2. a duplicate plate: lost, with the police GD number; the QR is replaced
    const duplicate = await call<{ id: string; application_no: string }>(
      page,
      'POST',
      `/fleet/registrations/${registrationId}/requests/`,
      { type: 'DUPLICATE_PLATE', reason: 'LOST', gd_number: `GD-${tag}` },
    )
    const d = { id: duplicate.id, no: duplicate.application_no }
    await payIfDue(page, d)
    await verifyDocuments(page, d.id)
    await approveTask(page, d.no, 'officer')
    await expect
      .poll(async () => (await applicationDetail(page, d.id)).state, {
        timeout: 90_000,
        intervals: [1000],
      })
      .toBe('READY_FOR_COLLECTION')
    const afterDuplicate = await call<{ qr_url: string }>(
      page,
      'GET',
      `/fleet/registrations/${registrationId}/`,
    )
    expect(afterDuplicate.qr_url, 'a new QR on the new plate').not.toBe(before.qr_url)

    // ---- 3. the renewal: a fresh certificate is far from its end, so it is too early
    const renewal = await call<{ can_start: boolean }>(
      page,
      'GET',
      `/fleet/registrations/${registrationId}/fitness-renewal/`,
    )
    expect(renewal.can_start, 'a renewal waits until the certificate is near its end').toBe(false)

    // ---- the officer's screen shows the registration with the buyer
    await page.goto(`/officer/vehicles/${before.vehicle_id}`)
    // the screen is in Bangla, so it names the buyer in Bangla
    await expect(page.getByText(buyerBn).first()).toBeVisible({ timeout: 30_000 })
  } finally {
    await revokeRoles(page, me, grants)
  }
})
