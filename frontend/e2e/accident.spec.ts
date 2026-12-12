import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, issueViaApi, revokeRoles, submitCounterApplication } from './workflow-helpers'

// X4.2 (the X9.1 brief §5 table, the "enforcement (accident)" row): an accident is recorded
// against a registered vehicle, it shows on the vehicle's profile, and it reaches the report
// (the ACCIDENTS dataset).

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date())

test('an accident is recorded on a vehicle, shows on its profile and reaches the report', async ({
  page,
}) => {
  test.setTimeout(420_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['case_officer', 'officer'])
  let definitionId = ''
  try {
    // ---- a registered vehicle
    const app = await submitCounterApplication(page, tag)
    const registration = await issueViaApi(page, app)
    const reg = await call<{ vehicle_id: string }>(
      page,
      'GET',
      `/fleet/registrations/${registration}/`,
    )
    const profileOf = () =>
      call<{ accident_count?: number; counts?: { accident_count?: number } }>(
        page,
        'GET',
        `/fleet/vehicles/${reg.vehicle_id}/profile/`,
      )
    const countOf = (p: Awaited<ReturnType<typeof profileOf>>) =>
      p.accident_count ?? p.counts?.accident_count ?? 0
    const before = countOf(await profileOf())

    // ---- the officer records the accident against the chassis' vehicle
    const options = await call<{ divisions: { id: string }[] }>(
      page,
      'GET',
      '/enforcement/accidents/options/',
    )
    expect(options.divisions.length, 'a police division to record in').toBeGreaterThan(0)
    const accident = await call<{ id: string; accident_no: string; vehicles: unknown[] }>(
      page,
      'POST',
      '/enforcement/accidents/',
      {
        police_division_id: options.divisions[0]?.id,
        accident_date: today,
        location_bn: `ধানমন্ডি ${tag}`,
        location_en: `Dhanmondi ${tag}`,
        description_en: `X9.1 ${tag}`,
        vehicle_id: reg.vehicle_id,
      },
    )
    expect(accident.accident_no, 'the accident has its number').toBeTruthy()
    expect(accident.vehicles.length, 'the vehicle is on the record').toBe(1)

    // ---- it shows on the vehicle's profile
    await expect.poll(async () => countOf(await profileOf())).toBe(before + 1)

    // ---- the officer's accident list shows it on screen, by its number
    await page.goto('/officer/enforcement/accidents')
    await expect(page.getByText(accident.accident_no).first()).toBeVisible({ timeout: 30_000 })

    // ---- and it reaches the report: the ACCIDENTS dataset lists it by its number
    const definition = await call<{ id: string }>(page, 'POST', '/reports/saved/', {
      name_bn: `দুর্ঘটনা ${tag}`,
      name_en: `Accidents ${tag}`,
      dataset: 'ACCIDENTS',
      columns: ['accident_no'],
    })
    definitionId = definition.id
    const run = await call<{ rows: { accident_no?: string }[] }>(
      page,
      'POST',
      `/reports/saved/${definitionId}/run/`,
    )
    expect(
      run.rows.some((r) => r.accident_no === accident.accident_no),
      'the report lists the accident',
    ).toBeTruthy()
  } finally {
    if (definitionId) await apiJson(page, 'DELETE', `/reports/saved/${definitionId}/`)
    await revokeRoles(page, me, grants)
  }
})
