import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'

// E5 (P3.2): a counter application is submitted through the API, then walked through the four
// default steps (reviewer → inspector → traffic countersigner → approver) in the real inbox and
// review screens. The e2e officer has role `admin` (no approval rights), so the test temporarily
// grants it the roles it needs and ends those assignments at the end. Persons, vehicles and
// garages are history and stay: each run adds synthetic rows with unique numbers (NIDs 999…).

const PNG_B64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
type Id = { id: string }

async function upload(page: Page, purpose: string): Promise<string> {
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
    { purpose, b64: PNG_B64 },
  )
}

async function submitCounterApplication(
  page: Page,
  tag: string,
): Promise<{ id: string; no: string }> {
  const draft = await apiJson(page, 'POST', '/workflow/drafts/', { type: 'NEW' })
  expect(draft.status).toBe(201)
  const id = (draft.data as Id).id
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

test('a counter application goes through the four approval steps in the inbox to APPROVED', async ({
  page,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const rolesData = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
  const grants: string[] = []
  for (const code of ['operator', 'reviewer', 'inspector', 'traffic_countersigner', 'approver']) {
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

  try {
    const app = await submitCounterApplication(page, tag)

    const openFromInbox = async () => {
      await page.goto('/officer/approvals')
      await page.getByRole('tab', { name: /দাবিহীন/ }).click()
      const list = page.getByRole('list', { name: 'দাবিহীন' })
      await list.getByRole('link', { name: app.no }).click()
      await expect(page).toHaveURL(/\/officer\/approvals\/[0-9a-f-]{36}$/)
    }
    const approve = async () => {
      await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
      await page.getByLabel('মন্তব্য (ঐচ্ছিক)').fill('পরীক্ষা অনুমোদন')
      await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
      await expect(page.getByText('অনুমোদিত', { exact: true }).first()).toBeVisible({
        timeout: 15_000,
      })
    }

    // 1) reviewer: the gate blocks approval until every document is verified
    await openFromInbox()
    await expect(page.getByRole('heading', { name: app.no, level: 2 })).toBeVisible()
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'নথি যাচাই' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeDisabled()
    await page.getByRole('button', { name: 'বাতিল', exact: true }).first().click()
    const verify = page.getByRole('button', { name: 'যাচাই করুন', exact: true })
    await expect(verify.first()).toBeVisible({ timeout: 15_000 }) // the application has loaded
    const total = await verify.count()
    expect(total).toBeGreaterThanOrEqual(4) // NID copy, two photos, signed form
    for (let i = 0; i < total; i++) await verify.nth(i).click()
    await expect(page.getByText('যাচাইকৃত', { exact: true })).toHaveCount(total, { timeout: 20_000 })
    await expect(page.getByRole('alert').filter({ hasText: 'অনুমোদনের আগে প্রয়োজন' })).toHaveCount(
      0,
      {
        timeout: 15_000,
      },
    )
    await approve()

    // 2) inspector, 3) traffic countersigner: the chain moves one step at a time
    for (const n of [2, 3]) {
      await openFromInbox()
      await expect(page.getByRole('region', { name: 'অনুমোদনের ধাপ' })).toContainText(`${n}.`)
      await approve()
    }

    // 4) approver: the final step needs the documents verified and the fee paid (both hold)
    await openFromInbox()
    await approve()

    // the application ends APPROVED, with the events logged
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      state: string
    }
    expect(detail.state).toBe('APPROVED')
    const flow = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/workflow/`))
      .data as {
      steps: Array<{ status: string }>
    }
    expect(flow.steps.map((s) => s.status)).toEqual(['DONE', 'DONE', 'DONE', 'DONE'])
    const timeline = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/timeline/`))
      .data as Array<{
      event: string
    }>
    expect(timeline.filter((e) => e.event === 'STEP_APPROVED')).toHaveLength(4)
    expect(timeline.map((e) => e.event)).toContain('APPROVED')
    await page.goto(`/officer/applications/${app.id}`)
    await expect(page.getByText('অনুমোদিত').first()).toBeVisible()
  } finally {
    for (const id of grants.reverse())
      await apiJson(page, 'DELETE', `/iam/users/${me.id}/roles/${id}/`)
  }
})
