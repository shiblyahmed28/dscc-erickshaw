import { expect, test, type Page } from '@playwright/test'
import { apiJson, CITIZEN_URL, E2E_SECOND, loginAsOfficer } from './helpers'

// RD1.1: an administrator writes a new version of the ride tariff with the live calculator; the
// writer cannot approve it; a second administrator does, and the homepage's fare box shows the new
// fare. The numbers differ at every run, so the fare on the homepage can only come from this
// version. At the end the earlier numbers are in force again (as a new version: an approved one is
// never removed), the setting has its old value and the spec's landmarks and area are closed.

const SETTING = 'RIDE_ENABLED'

async function put(page: Page, value: boolean) {
  const r = await apiJson(page, 'POST', `/core/settings/${SETTING}/versions/`, {
    value,
    reason: 'e2e: ride tariff',
  })
  expect(r.status, JSON.stringify(r.data)).toBeLessThan(300)
}

interface Row {
  id: string
  code?: string
  name_en: string
}
type Numbers = Record<string, unknown> & { id: string; version_no: number; updated_at: string }

/** Used when no version was in force: the example of the specification (RIDE_SPEC §4). */
const EXAMPLE = {
  base_fare: '30',
  base_km: '1',
  per_km: '12.50',
  min_fare: '30',
  prebook_fee: '10',
  night_start: '22:00',
  night_end: '06:00',
  night_multiplier: '1.25',
  rounding: 5,
}
const NUMBERS = [
  ...Object.keys(EXAMPLE),
  'per_wait_min',
  'free_wait_min',
  'booking_fee',
  'zone_multiplier',
  'cancel_fee_after_arrival',
]

const inForce = async (page: Page) =>
  (
    (await apiJson(page, 'GET', '/ride/admin/tariffs/?in_force=true')).data as {
      results: Numbers[]
    }
  ).results[0]

async function open(page: Page, active: boolean) {
  for (const what of ['areas', 'places']) {
    const rows = (await apiJson(page, 'GET', `/ride/admin/${what}/`)).data as Row[]
    for (const r of rows.filter((x) => x.code === 'E2E' || x.name_en.startsWith('E2E ')))
      expect(
        (await apiJson(page, 'PATCH', `/ride/admin/${what}/${r.id}/`, { is_active: active }))
          .status,
      ).toBe(200)
  }
}

/** A landmark at a point inside the service area of the demonstration data (or made here). */
async function ready(page: Page) {
  const areas = (await apiJson(page, 'GET', '/ride/admin/areas/')).data as { code: string }[]
  if (!areas.some((a) => a.code === 'E2E')) {
    const ring = [
      [90.4, 23.7],
      [90.43, 23.7],
      [90.43, 23.74],
      [90.4, 23.74],
      [90.4, 23.7],
    ]
    const made = await apiJson(page, 'POST', '/ride/admin/areas/', {
      code: 'E2E',
      name_bn: 'ই২ই এলাকা',
      name_en: 'E2E area',
      boundary: { type: 'Polygon', coordinates: [ring] },
    })
    expect(made.status, JSON.stringify(made.data)).toBe(201)
  }
  const places = (await apiJson(page, 'GET', '/ride/admin/places/')).data as { name_en: string }[]
  for (const [name_bn, name_en, lat, lng] of [
    ['ই২ই শুরু', 'E2E start', 23.7085, 90.4125],
    ['ই২ই শেষ', 'E2E end', 23.7265, 90.412],
  ] as const) {
    if (places.some((p) => p.name_en === name_en)) continue
    const made = await apiJson(page, 'POST', '/ride/admin/places/', {
      name_bn,
      name_en,
      lat,
      lng,
      sort: 90_000,
    })
    expect(made.status, JSON.stringify(made.data)).toBe(201)
  }
}

test('one administrator writes a tariff, another approves it, the homepage shows the fare', async ({
  page,
  browser,
}) => {
  test.setTimeout(180_000)
  await page.goto('/officer/ride/tariff')
  // level 2: the top bar repeats the title
  await expect(
    page.getByRole('heading', { name: 'ভাড়ার তালিকা', exact: true, level: 2 }),
  ).toBeVisible({ timeout: 30_000 })
  await ready(page)
  await open(page, true)
  const before = await inForce(page)
  const settings = (await apiJson(page, 'GET', '/core/settings/')).data as {
    settings: { key: string; value: unknown }[]
  }
  const was = settings.settings.find((s) => s.key === SETTING)

  // ---- 1) a new version: a fare far above any other, different at every run
  const fare = 1000 + (Math.floor(Date.now() / 1000) % 8000)
  await page.getByRole('button', { name: 'নতুন সংস্করণ' }).click()
  const form = page.getByRole('form', { name: 'নতুন সংস্করণ' })
  await form.getByLabel('কবে থেকে').fill('2026-01-01T00:00') // long past: from the approval on
  await form.getByLabel('শুরুর ভাড়া (৳)').fill(String(fare))
  await form.getByLabel('শুরুর ভাড়ায় কত কিমি').fill('20')
  await form.getByLabel('এরপর প্রতি কিমি (৳)').fill('10')
  await form.getByLabel('সর্বনিম্ন ভাড়া (৳)').fill('30')
  await form.getByLabel('রাতের গুণক').fill('1')
  await form.getByLabel('ভাড়া পূর্ণ করা').selectOption('1')
  for (const box of await form.getByRole('group', { name: 'জোনের গুণক' }).getByRole('textbox').all())
    await box.fill('')
  await form.getByLabel('নোট').fill(`e2e ${fare}`)

  // the calculator follows the form: 3 km lie inside the base distance
  const digits = (n: number) => n.toLocaleString('bn-BD')
  await expect(page.getByTestId('ride-calc-fare')).toContainText(digits(fare))
  const saved = page.waitForResponse(
    (r) => r.url().endsWith('/ride/admin/tariffs/') && r.request().method() === 'POST',
  )
  await form.getByRole('button', { name: 'সংরক্ষণ করুন' }).click()
  const draft = (await (await saved).json()) as { id: string; version_no: number }

  // ---- 2) the writer may not approve: no button, and the server refuses as well
  const mine = page.getByRole('row').filter({ hasText: 'খসড়া' }).first()
  await expect(mine).toBeVisible()
  await expect(mine.getByRole('button', { name: 'অনুমোদন করুন' })).toHaveCount(0)
  const refused = await apiJson(page, 'POST', `/ride/admin/tariffs/${draft.id}/approve/`, {
    seen: (draft as unknown as Numbers).updated_at,
  })
  expect(refused.status).toBe(422)

  // ---- 3) the second administrator approves it
  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const second = await other.newPage()
  await loginAsOfficer(second, '/officer/ride/tariff', E2E_SECOND)
  const row = second
    .getByRole('row')
    .filter({ hasText: `সংস্করণ ${draft.version_no.toLocaleString('bn-BD')}` })
    .first()
  await row.getByRole('button', { name: 'অনুমোদন করুন' }).click()
  await second.getByRole('dialog').getByRole('button', { name: 'অনুমোদন করুন' }).click()

  // ---- 4) the homepage, without a sign-in
  try {
    await expect(row).toContainText('কার্যকর')
    await put(page, true)
    const visitor = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    const home = await visitor.newPage()
    await home.goto(`${CITIZEN_URL}/`)
    const box = home.locator('#fare')
    await expect(box).toBeVisible()
    await box.getByLabel('কোথা থেকে').selectOption({ label: 'ই২ই শুরু' })
    await box.getByLabel('কোথায় যাবেন').selectOption({ label: 'ই২ই শেষ' })
    await box.getByRole('button', { name: 'ভাড়া দেখুন' }).click()
    await expect(box.locator('.fare-amount')).toContainText(digits(fare))
    await expect(box).toContainText('ডিএসসিসি নির্ধারিত ভাড়া')
    // the same place twice is refused in plain words
    await box.getByLabel('কোথায় যাবেন').selectOption({ label: 'ই২ই শুরু' })
    await box.getByRole('button', { name: 'ভাড়া দেখুন' }).click()
    await expect(box).toContainText('একই জায়গা')
    await visitor.close()
  } finally {
    await put(page, was?.value === true)
    await open(page, false)
    const old = before ? Object.fromEntries(NUMBERS.map((k) => [k, before[k]])) : { ...EXAMPLE }
    const back = await apiJson(page, 'POST', '/ride/admin/tariffs/', {
      ...old,
      effective_from: new Date().toISOString(),
      note: 'e2e: the earlier numbers again',
    })
    expect(back.status, JSON.stringify(back.data)).toBe(201)
    const again = back.data as Numbers
    const ok = await apiJson(second, 'POST', `/ride/admin/tariffs/${again.id}/approve/`, {
      seen: again.updated_at,
    })
    expect(ok.status, JSON.stringify(ok.data)).toBe(200)
    await other.close()
  }
})
