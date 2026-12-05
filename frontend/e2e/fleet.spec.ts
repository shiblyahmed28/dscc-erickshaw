import { randomBytes, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { banglaTag, apiJson } from './helpers'

// Fleet journey (P2.2). The e2e officer has role `admin`, which cannot create vehicles, garages or
// persons, so the test temporarily gives it the `officer` role and ends that assignment at the end.
// Vehicles and persons are history and are never deleted: each run adds a few synthetic rows with
// unique numbers (NIDs start with 999). X7.3: a garage is created only by a licence, so the test
// takes one the seed licensed and edits it; the owner link is cleared again at the end.

const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==',
  'base64',
)
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')

type Id = { id: string }

test('vehicle with photos, duplicate warning, driver shifts, garage on the map', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const chassis = `E2E-CH-${tag}`
  const people: Record<string, string> = {}

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const rolesData = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
  const officer = roles.find((r) => r.code === 'officer')
  const grant = await apiJson(page, 'POST', `/iam/users/${me.id}/roles/`, {
    role_id: officer?.id,
    scope_type: 'ALL',
    scope_ids: [],
    valid_from: null,
    valid_to: null,
  })
  expect(grant.status).toBe(201)
  const assignmentId = (grant.data as Id).id
  let garageId = ''

  const person = async (label: string, driver: boolean) => {
    const r = await apiJson(page, 'POST', '/person/persons/', {
      nid: nid(),
      name_bn: banglaTag(`পরীক্ষা ${label} ${tag}`),
      name_en: `E2E ${label} ${tag}`,
      date_of_birth: '1988-03-12',
      gender: 'MALE',
      mobile: '01712344521',
      as_owner: !driver,
      as_driver: driver,
    })
    expect(r.status).toBe(201)
    people[label] = (r.data as Id).id
  }

  try {
    await person('owner', false)
    await person('A', true)
    await person('B', true)
    await person('C', true)

    // 1) add the vehicle through the UI: owner picked by name, no zone, capacity 4
    await page.goto('/officer/vehicles/new')
    await page.getByLabel(/মালিক খুঁজুন/).fill(tag)
    await page.getByRole('button', { name: new RegExp(banglaTag(`পরীক্ষা owner ${tag}`)) }).click()
    // X2 audit: typed numbers belong to a migrated vehicle; a new one picks an approved chassis
    await page.getByRole('button', { name: 'স্থানান্তরিত যান (নম্বর লিখুন)' }).click()
    await page.getByLabel('চেসিস নম্বর').fill(chassis.toLowerCase().replace(/-/g, ' - '))
    await page.getByLabel('মোটর নম্বর').fill(`E2E-MT-${tag}`)
    await page.getByLabel('যাত্রী ধারণক্ষমতা').selectOption('4')
    await page.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }).click()
    await expect(page).toHaveURL(/\/officer\/vehicles\/[0-9a-f-]{36}$/)
    const vehicleUrl = page.url()
    const vehicleId = vehicleUrl.split('/').pop() ?? ''
    // the profile page: chassis in the heading, status chip, owner section with the NID
    await expect(
      page.getByRole('heading', { name: chassis.replace(/-/g, ''), level: 2 }),
    ).toBeVisible() // stored normalised
    await expect(page.getByText(/খসড়া/).first()).toBeVisible()
    // the owner's NID in full, at once, with no reveal step (X2.1, ADR-X01)
    const owner = page.getByRole('region', { name: 'মালিক', exact: true })
    await expect(owner.getByTestId('nid-value')).toContainText(/[০-৯]{10}/)
    await expect(owner.getByTestId('nid-value')).not.toContainText('•')
    await expect(owner.getByRole('button', { name: 'লুকান' })).toHaveCount(0)

    // 2) the same chassis again shows a live warning; saving is refused by the server too
    await page.goto('/officer/vehicles/new')
    await page.getByLabel(/মালিক খুঁজুন/).fill(tag)
    await page.getByRole('button', { name: new RegExp(banglaTag(`পরীক্ষা owner ${tag}`)) }).click()
    // X2 audit: typed numbers belong to a migrated vehicle; a new one picks an approved chassis
    await page.getByRole('button', { name: 'স্থানান্তরিত যান (নম্বর লিখুন)' }).click()
    await page.getByLabel('চেসিস নম্বর').fill(chassis)
    await expect(page.getByRole('alert').first()).toContainText(
      'এই চেসিস নম্বরে আগেই একটি যানবাহন আছে',
      {
        timeout: 15_000,
      },
    )
    await page.getByLabel('মোটর নম্বর').fill(`OTHER-${tag}`)
    await page.getByLabel('যাত্রী ধারণক্ষমতা').selectOption('2')
    await page.getByRole('button', { name: 'ই-রিকশা সংরক্ষণ করুন' }).click()
    await expect(
      page.getByRole('alert').filter({ hasText: 'আগেই একটি যানবাহন নথিভুক্ত আছে' }),
    ).toBeVisible()

    // 3) six photos
    await page.goto(vehicleUrl)
    for (const view of ['FRONT', 'BACK', 'LEFT', 'RIGHT', 'CHASSIS_NO', 'MOTOR_NO']) {
      const slot = page.getByTestId(`photo-${view}`)
      await slot
        .locator('input[type=file]')
        .setInputFiles({ name: `${view}.png`, mimeType: 'image/png', buffer: PNG })
      await expect(slot.getByRole('img')).toBeVisible({ timeout: 30_000 })
    }
    const photos = (
      (await apiJson(page, 'GET', `/fleet/vehicles/${vehicleId}/`)).data as { photos: unknown[] }
    ).photos
    expect(photos).toHaveLength(6)

    // 4) drivers: A day, B night, C day refused (the server's Bangla message is shown)
    const assign = async (label: string, shift: string) => {
      await page.getByRole('button', { name: 'চালক নিযুক্ত করুন' }).first().click()
      const dialog = page.getByRole('dialog')
      await dialog.getByLabel(/চালক খুঁজুন/).fill(`${label} ${tag}`)
      await dialog
        .getByRole('button', { name: new RegExp(banglaTag(`পরীক্ষা ${label} ${tag}`)) })
        .click()
      await dialog.getByLabel('শিফট').selectOption(shift)
      await dialog.getByRole('button', { name: 'নিযুক্ত করুন' }).click()
      return dialog
    }
    await (await assign('A', 'DAY')).waitFor({ state: 'hidden' })
    await (await assign('B', 'NIGHT')).waitFor({ state: 'hidden' })
    const refused = await assign('C', 'DAY')
    await expect(refused.getByRole('alert')).toContainText('শিফটে আগেই একজন চালক আছেন')
    await refused.getByRole('button', { name: 'বাতিল' }).click()
    // driver A is busy on another vehicle: refused by the API as well
    const other = await apiJson(page, 'POST', '/fleet/vehicles/', {
      owner_person: people.owner,
      acquired_by: 'MIGRATION',
      chassis_no: `E2E-CH2-${tag}`,
      motor_no: `E2E-MT2-${tag}`,
      passenger_capacity: 2,
    })
    expect(other.status).toBe(201)
    const busy = await apiJson(
      page,
      'POST',
      `/fleet/vehicles/${(other.data as Id).id}/assign-driver/`,
      {
        driver_person: people.A,
        shift: 'DAY',
      },
    )
    expect(busy.status).toBe(422)
    expect((busy.data as { code: string }).code).toBe('ASSIGNMENT_DRIVER_SHIFT_TAKEN')
    const full = await apiJson(page, 'POST', `/fleet/vehicles/${vehicleId}/assign-driver/`, {
      driver_person: people.C,
      shift: 'FULL',
    })
    expect((full.data as { code: string }).code).toBe('ASSIGNMENT_FULL_CONFLICT_VEHICLE')

    // 5) a garage on the map: the pin sets the ward. X7.3 retired the hand-made garage (a
    // garage is created only by a licence), so the e2e takes a garage the seed licensed and
    // edits its pin in the officer's screen — the map click and the ward detection are what
    // this section is about.
    const wardsGeo = (await apiJson(page, 'GET', '/geo/wards/geojson/')).data as {
      features: Array<{ geometry: { type: string; coordinates: number[][][] | number[][][][] } }>
    }
    const g = wardsGeo.features[0]?.geometry
    const ring =
      (g?.type === 'MultiPolygon'
        ? (g.coordinates as number[][][][])[0]?.[0]
        : (g?.coordinates as number[][][] | undefined)?.[0]) ?? []
    const lon = ring.reduce((s, p) => s + (p[0] ?? 0), 0) / ring.length
    const lat = ring.reduce((s, p) => s + (p[1] ?? 0), 0) / ring.length
    // a garage that may be picked: approved, active, with a live licence and a free place
    // (REVISION_X §8.6) — the picker holds exactly those
    const pickable = (await apiJson(page, 'GET', '/workflow/wizard/garages/')).data as Array<{
      id: string
      free_places: number
      licence_no: string
      licence_valid_to: string
    }>
    const garage = pickable.find((x) => x.free_places > 0) ?? pickable[0]
    expect(garage, 'the seed has a licensed garage with a free place').toBeTruthy()
    garageId = garage?.id ?? ''
    expect(garage?.licence_no).toBeTruthy()
    // the garage's operator is the vehicle's owner, so the profile shows the two as one
    const owned = await apiJson(page, 'PATCH', `/geo/garages/${garageId}/`, {
      owner_person: people.owner,
    })
    expect(owned.status, JSON.stringify(owned.data)).toBe(200)

    // the pin is moved in the officer's screen: the ward is detected from the click
    await page.goto(`/officer/garages/${garageId}/edit`)
    await expect(page.getByLabel('নাম (বাংলা)')).toBeVisible({ timeout: 30_000 })
    await page
      .getByRole('region', { name: 'পিন বসাতে মানচিত্রে ক্লিক করুন' })
      .click({ position: { x: 200, y: 160 } })
    await expect(page.getByLabel('দ্রাঘিমাংশ')).not.toHaveValue('')
    await page.getByLabel('দ্রাঘিমাংশ').fill(String(lon))
    await page.getByLabel('অক্ষাংশ').fill(String(lat))
    await expect(page.getByTestId('ward-note')).toContainText('ওয়ার্ড', { timeout: 15_000 })
    await page.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
    await expect(page).toHaveURL(/\/officer\/garages$/)
    const garages = (await apiJson(page, 'GET', '/geo/garages/')).data as Array<{
      id: string
      name_en: string
      ward_number: number
      garage_no: string
    }>
    const mine = garages.find((x) => x.id === garageId)
    expect(mine?.garage_no).toMatch(/^GAR-/)
    expect(mine?.ward_number).toBeGreaterThan(0)
    const geojson = (await apiJson(page, 'GET', '/geo/garages/geojson/')).data as {
      features: Array<{ id: string }>
    }
    expect(geojson.features.map((f) => f.id)).toContain(garageId)

    // 6) assign it as the primary garage; the garage owner is the vehicle owner. The vehicle
    // page offers only approved garages (audit X1)
    await page.goto(vehicleUrl)
    await page.getByRole('button', { name: 'গ্যারেজ নির্ধারণ করুন' }).click()
    await page.getByRole('dialog').getByLabel('গ্যারেজ', { exact: true }).selectOption(garageId)
    await page.getByRole('dialog').getByRole('button', { name: 'নিযুক্ত করুন' }).click()
    await expect(page.getByText('গ্যারেজের মালিক = গাড়ির মালিক')).toBeVisible({ timeout: 15_000 })
  } finally {
    // X7.3: the garage is one the seed licensed, not a row this run made, so it is **not**
    // closed here — closing it would take it out of the picker for the other specs. The owner
    // link is cleared instead, so the next run starts from the seed's state.
    if (garageId) {
      await apiJson(page, 'PATCH', `/geo/garages/${garageId}/`, { owner_person: null })
    }
    await apiJson(page, 'DELETE', `/iam/users/${me.id}/roles/${assignmentId}/`)
  }
})
