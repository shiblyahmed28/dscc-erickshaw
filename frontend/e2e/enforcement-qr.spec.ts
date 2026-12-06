import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson, registerCitizen } from './helpers'
import { grantRoles, issueViaApi, revokeRoles, submitCounterApplication } from './workflow-helpers'

// X4.1 (the X9.1 brief §5 table, the enforcement row): an officer files a case against a vehicle
// **by its QR**, the citizen sees the case, the citizen pays the fine, and the case settles.
//
// The QR is the plate's own token (the one printed on the Blue Book). The officer scans it and the
// server resolves it to the vehicle — that is the point of the chain: the officer never types the
// plate.
//
// The fine is **not** a number the client sends: it comes from the offence's effective-dated fine
// version (the fee table), and the invoice is made when the case is filed. The case settles when
// the money lands (the finance hook).

const OFFENCE = 'R19-OVERSPEED'

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

test('a case filed by QR is seen by the citizen, paid and settled', async ({ page, browser }) => {
  test.setTimeout(420_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['case_officer', 'officer'])
  const citizen = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    // ---- a registered vehicle with a plate and its QR
    const app = await submitCounterApplication(page, tag)
    const registration = await issueViaApi(page, app)
    const reg = await call<{
      qr_url: string
      plate_no_bn: string
      vehicle_id: string
    }>(page, 'GET', `/fleet/registrations/${registration}/`)
    expect(reg.plate_no_bn, 'the vehicle has a plate').toBeTruthy()
    expect(reg.qr_url, 'the registration carries its QR').toContain('/qr/')

    // ---- the owner, in full (ADR-X01): the citizen of this vehicle
    const profile = await call<{ owner: { person_id: string; nid: string; name_bn: string } }>(
      page,
      'GET',
      `/fleet/vehicles/${reg.vehicle_id}/profile/`,
    )
    const owner = profile.owner
    expect(owner?.nid, 'the owner has a NID').toBeTruthy()

    // ---- the officer scans the QR: the server resolves it to the vehicle
    const token = reg.qr_url.split('/qr/')[1]?.split('/')[0] ?? ''
    expect(token, 'the QR carries a token').toBeTruthy()
    const resolved = await call<{
      result: string
      target_type: string
      target_id: string
      path: string
    }>(page, 'GET', `/qr/${token}/resolve/`)
    expect(resolved.result).toBe('OK')
    expect(resolved.target_type).toBe('VEHICLE')

    // ---- the offence and the division the officer files in
    const opts = await call<{
      offences: { offence_code: string; fine_amount: string }[]
      divisions: { id: string; name_en: string }[]
    }>(page, 'GET', '/enforcement/cases/options/')
    const offence = opts.offences.find((o) => o.offence_code === OFFENCE)
    expect(offence, `the ${OFFENCE} offence is known`).toBeTruthy()
    expect(opts.divisions.length, 'a police division to file in').toBeGreaterThan(0)

    // ---- the preview says who pays and how much, before anything is saved
    const preview = await call<{
      payer: string
      payer_role: string
      fines: { offence_code: string; amount: string }[]
      total: string
    }>(page, 'POST', '/enforcement/cases/preview/', {
      subject_type: 'VEHICLE',
      subject_id: resolved.target_id,
      offence_codes: [OFFENCE],
    })
    expect(Number(preview.total), 'the preview names the fine').toBeGreaterThan(0)

    // ---- the officer files the case
    const filed = await call<{ id: string; case_no: string; status: string }>(
      page,
      'POST',
      '/enforcement/cases/',
      {
        subject_type: 'VEHICLE',
        subject_id: resolved.target_id,
        police_division_id: opts.divisions[0]?.id,
        place: 'রাস্তা, ধানমন্ডি',
        notes: `X9.1: the QR chain ${tag}`,
        offence_code: OFFENCE,
      },
    )
    expect(filed.case_no, 'the case has a number').toBeTruthy()
    expect(filed.status).toBe('FILED')

    // ---- the fine invoice was made when the case was filed
    const detail = await call<{
      id: string
      status: string
      invoice: { id: string; status: string; total: string } | null
    }>(page, 'GET', `/enforcement/cases/${filed.id}/`)
    expect(detail.invoice, 'the case carries its fine invoice').toBeTruthy()
    expect(detail.invoice?.status).toBe('UNPAID')

    // ---- the citizen: the owner signs up and links their account to the same person by NID
    const citizenPage = await citizen.newPage()
    await registerCitizen(citizenPage, `enf.${tag}@example.com`, owner?.name_bn ?? 'পরীক্ষা মালিক')
    const linked = await apiJson(citizenPage, 'PUT', '/citizen/me/profile/', {
      nid: owner?.nid,
      mobile: '01712345678',
      name_en: 'E2E OWNER',
      name_bn: owner?.name_bn ?? 'পরীক্ষা মালিক',
      date_of_birth: '1988-03-12',
      gender: 'MALE',
    })
    expect(linked.status, `link the citizen to the owner: ${JSON.stringify(linked.data)}`).toBe(201)

    // ---- the citizen sees the case, with the fine and the invoice to pay
    // (the endpoint answers a plain list of the citizen's own cases)
    const list = (await apiJson(citizenPage, 'GET', '/citizen/cases/')).data as Row[]
    const mine = list.find((c) => c.case_no === filed.case_no)
    expect(mine, 'the citizen sees their own case').toBeTruthy()
    expect(mine?.status).toBe('FILED')
    const invoice = mine?.invoice as { id: string; status: string; can_pay: boolean } | null
    expect(invoice?.can_pay, 'the citizen may pay the fine').toBe(true)

    // ---- the citizen pays it
    const paid = await apiJson(citizenPage, 'POST', `/citizen/invoices/${invoice?.id}/mock-pay/`)
    expect(paid.status, `pay the fine: ${JSON.stringify(paid.data)}`).toBe(200)

    // ---- the case settles when the money lands (the finance hook)
    await expect
      .poll(
        async () =>
          (await call<{ status: string }>(page, 'GET', `/enforcement/cases/${filed.id}/`)).status,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe('SETTLED')

    // ---- and the citizen's receipt is on the case
    const settledList = (await apiJson(citizenPage, 'GET', '/citizen/cases/')).data as Row[]
    const done = settledList.find((c) => c.case_no === filed.case_no)
    expect(done?.status).toBe('SETTLED')
    expect((done?.receipts as unknown[])?.length ?? 0, 'the citizen has a receipt').toBeGreaterThan(
      0,
    )
  } finally {
    await citizen.close()
    await revokeRoles(page, me, grants)
  }
})
