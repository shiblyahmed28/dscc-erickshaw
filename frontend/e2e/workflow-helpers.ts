import { randomInt } from 'node:crypto'
import { expect, type Page } from '@playwright/test'
import { apiJson } from './helpers'
import { makePng } from './images'

// Shared by the approvals (E5) and fitness (E6) specs: a counter application submitted through the
// API, and temporary role grants for the e2e officer (who is `admin`, without approval rights).

const PNG_B64 = makePng(800, 600).toString('base64')
const SIGNATURE_B64 = makePng(400, 120).toString('base64')
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
type Id = { id: string }

async function upload(page: Page, purpose: string, b64: string = PNG_B64): Promise<string> {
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
): Promise<{ id: string; no: string }> {
  // W5.2: the form is bought first (cash at the counter), which issues the application number
  const draft = await apiJson(page, 'POST', '/workflow/drafts/', {
    type: 'NEW',
    basic: { name_bn: `পরীক্ষা মালিক ${tag}`, name_en: `E5 Owner ${tag}`, mobile: '01712344521' },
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
  const models = (await apiJson(page, 'GET', '/workflow/wizard/models/')).data as Array<{
    id: string
  }>
  const wards = (await apiJson(page, 'GET', '/workflow/wizard/wards/')).data as {
    features: Array<{ geometry: { type: string; coordinates: number[][][] | number[][][][] } }>
  }
  const g = wards.features[0]?.geometry
  const ring =
    (g?.type === 'MultiPolygon'
      ? (g.coordinates as number[][][][])[0]?.[0]
      : (g?.coordinates as number[][][])[0]) ?? []
  const lon = ring.reduce((s, p) => s + (p[0] ?? 0), 0) / ring.length
  const lat = ring.reduce((s, p) => s + (p[1] ?? 0), 0) / ring.length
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
        name_bn: `পরীক্ষা মালিক ${tag}`,
        name_en: `E5 Owner ${tag}`,
        date_of_birth: '1988-03-12',
        gender: 'MALE',
        mobile: '01712344521',
        ...(ownerEmail ? { email: ownerEmail } : {}),
        ...ownerExtra,
      },
    },
    vehicle: {
      mode: 'new',
      vehicle: { chassis_no: `E5-CH-${tag}`, motor_no: `E5-MT-${tag}`, model: models[0]?.id },
    },
    zone_garage: {
      op_zone_id: zones[0]?.id,
      owner_is_garage_owner: true,
      garage: {
        mode: 'new',
        garage: { name_bn: `গ্যারেজ ${tag}`, name_en: `E5 Garage ${tag}`, lon, lat, capacity: 5 },
      },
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
  return { id, no: (done.data as { application_no: string }).application_no }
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

/**
 * Walks a submitted NEW application through the whole default chain by API (reviewer, inspector
 * with a passing inspection, Traffic countersign, approver) and waits for the registration.
 * The e2e officer must hold the roles (see ``grantRoles``). Returns the registration id.
 */
export async function issueViaApi(page: Page, app: { id: string; no: string }): Promise<string> {
  const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
    vehicle_id: string
    documents: Array<{ id: string; file: string | null }>
  }
  const reviewer = await taskFor(page, app.no, 'verification_officer')
  for (const d of detail.documents.filter((x) => x.file)) {
    const r = await apiJson(
      page,
      'POST',
      `/workflow/applications/${app.id}/documents/${d.id}/verify/`,
      { status: 'VERIFIED' },
    )
    expect(r.status, 'verify document').toBe(200)
  }
  expect(
    (await apiJson(page, 'POST', `/workflow/approval-tasks/${reviewer}/approve/`, {})).status,
  ).toBe(200)

  const started = (
    await apiJson(page, 'POST', '/compliance/inspections/', {
      vehicle: detail.vehicle_id,
      kind: 'INITIAL',
      application_id: app.id,
    })
  ).data as { id: string; items: Array<{ code: string }>; fee?: { invoice_id: string } | null }
  await payFitnessFee(page, started)
  const results = started.items.map((i) => ({
    item: i.code,
    passed: true,
    measured_value: i.code === 'HORN' ? 38 : i.code === 'SPEED_CONTROLLER' ? 24 : null,
  }))
  await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/results/`, { results })
  const done = await apiJson(page, 'POST', `/compliance/inspections/${started.id}/complete/`)
  expect((done.data as { result: string }).result).toBe('PASS')
  const inspector = await taskFor(page, app.no, 'police_inspector')
  expect(
    (await apiJson(page, 'POST', `/workflow/approval-tasks/${inspector}/approve/`, {})).status,
  ).toBe(200)
  const traffic = await taskFor(page, app.no, 'police_countersigner')
  expect(
    (await apiJson(page, 'POST', `/workflow/approval-tasks/${traffic}/countersign/`, {})).status,
  ).toBe(200)
  const approver = await taskFor(page, app.no, 'cro')
  const finalApproval = await apiJson(
    page,
    'POST',
    `/workflow/approval-tasks/${approver}/approve/`,
    {
      comment: 'ok',
      // R3.2: the chassis is typed in by hand, so the final approver must decide about the master
      chassis_decision: { add_to_master: false, reason: 'e2e: not added to the master' },
    },
  )
  expect(finalApproval.status, JSON.stringify(finalApproval.data)).toBe(200)
  let id = ''
  await expect
    .poll(
      async () => {
        const r = (await apiJson(page, 'GET', `/fleet/registrations/?application=${app.id}`))
          .data as {
          results: Array<{ id: string }>
        }
        id = r.results[0]?.id ?? ''
        return id
      },
      { timeout: 90_000, intervals: [1000] },
    )
    .not.toBe('')
  return id
}
