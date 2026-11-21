import { randomInt } from 'node:crypto'
import { expect, type Page } from '@playwright/test'
import { apiJson } from './helpers'

// Shared by the approvals (E5) and fitness (E6) specs: a counter application submitted through the
// API, and temporary role grants for the e2e officer (who is `admin`, without approval rights).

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

export async function submitCounterApplication(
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
