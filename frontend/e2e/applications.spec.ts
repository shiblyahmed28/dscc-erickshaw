import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { makePng } from './images'
import { apiJson, banglaTag, pickE2eArea } from './helpers'
import {
  grantRoles,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
} from './workflow-helpers'

// E3: a counter operator enters a complete application in one guided flow and resumes a draft.
// The e2e officer has role `admin`; it is temporarily given the `operator` role (the counter role)
// and that assignment is ended at the end. Applications, persons, vehicles and garages are history
// and are never deleted: each run adds one submitted application with unique numbers (NIDs 999…).

const PNG = makePng(800, 600)
const SIGNATURE = makePng(400, 120)
const BN = '০১২৩৪৫৬৭৮৯'
const toBn = (s: string) => s.replace(/\d/g, (d) => BN[Number(d)] ?? d)
const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')

type Id = { id: string }

async function enterPerson(page: Page, nidValue: string, nameBn: string, withArea = false) {
  await page.getByLabel('এনআইডি নম্বর').fill(toBn(nidValue))
  await page.getByRole('button', { name: 'এনআইডি যাচাই করুন' }).click()
  await expect(page.getByText('এই এনআইডির কোনো রেকর্ড নেই: তথ্য লিখুন')).toBeVisible()
  await page.getByLabel('নাম (বাংলা)').fill(nameBn)
  await page.getByLabel('জন্ম তারিখ').fill('1988-03-12')
  await page.getByLabel('লিঙ্গ').selectOption('MALE')
  if (withArea) await pickE2eArea(page)
  await page.getByRole('button', { name: 'এই তথ্য ব্যবহার করুন' }).click()
}

test('counter application: owner, vehicle, zone & garage, two drivers, documents, submit; resume a draft', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const ownerName = `পরীক্ষা মালিক ${banglaTag(tag)}`

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const rolesData = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
  const operator = roles.find((r) => r.code === 'data_entry_operator')
  const grant = await apiJson(page, 'POST', `/iam/users/${me.id}/roles/`, {
    role_id: operator?.id,
    scope_type: 'ALL',
    scope_ids: [],
    valid_from: null,
    valid_to: null,
  })
  expect(grant.status).toBe(201)
  const assignmentId = (grant.data as Id).id

  try {
    // 1) start a NEW counter application
    await page.goto('/officer/applications')
    await page.getByRole('button', { name: 'নতুন কাউন্টার আবেদন' }).click()
    // W5.2: the form is sold first (cash at the counter), which issues the number
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('মোবাইল নম্বর').fill('01712344521')
    await dialog.getByLabel('নাম (ইংরেজি)').fill(`E2E BUYER ${tag}`)
    await dialog.getByLabel('কাগজের রসিদ নম্বর').fill(`F-${tag}`)
    await dialog.getByRole('button', { name: 'ফি নিন ও নম্বর দিন' }).click()
    await expect(page).toHaveURL(/\/officer\/applications\/drafts\/[0-9a-f-]{36}\/owner$/)
    const draftId = page.url().split('/').at(-2) ?? ''
    await expect(page.getByRole('heading', { level: 2 }).first()).toContainText('APP-')

    // 2) owner: a new person (nothing is created yet)
    const ownerNid = nid()
    await enterPerson(page, ownerNid, ownerName, true)
    await expect(page.getByText(ownerName)).toBeVisible()
    await expect(page.getByText(toBn(ownerNid))).toBeVisible() // in full (ADR-X01)
    await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

    // 3) vehicle: a new one with an approved model
    await expect(page.getByRole('heading', { name: 'যানবাহন', level: 2 })).toBeVisible()
    // R3.2: the chassis is picked from the DSCC list; this one is not in it, so type it in
    await page.getByRole('button', { name: 'চেসিস পাওয়া যায়নি: নিজে লিখব' }).click()
    await page.getByLabel('চেসিস নম্বর', { exact: true }).fill(`E3-CH-${tag}`)
    await page.getByLabel('মোটর নম্বর', { exact: true }).fill(`E3-MT-${tag}`)
    await page.getByLabel('অনুমোদিত মডেল').selectOption({ index: 1 })
    await page.getByRole('button', { name: 'এই যানবাহনের তথ্য ব্যবহার করুন' }).click()
    await expect(page.getByText(`E3CH${tag.toUpperCase()}`)).toBeVisible()
    await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()
    await expect(page.getByRole('heading', { name: 'অঞ্চল ও গ্যারেজ', level: 2 })).toBeVisible()

    // nothing was created for the owner or the vehicle yet
    const before = (
      await apiJson(page, 'GET', `/fleet/vehicles/check-duplicates/?chassis_no=E3-CH-${tag}`)
    ).data as { duplicates: unknown[] }
    expect(before.duplicates).toHaveLength(0)

    // 4) leave and resume from "My drafts": the wizard reopens at the first incomplete step
    await page.goto('/officer/applications')
    await page.getByRole('tab', { name: 'আমার খসড়া' }).click()
    const mine = page.getByRole('list', { name: 'আমার খসড়া' })
    await expect(mine).toContainText(ownerName)
    await expect(mine).toContainText('ধাপ ২ / ৬')
    await mine.getByRole('link', { name: 'চালিয়ে যান' }).first().click()
    await expect(page.getByRole('heading', { name: 'অঞ্চল ও গ্যারেজ', level: 2 })).toBeVisible()

    // 5) zone and a new garage placed by coordinates inside a ward
    // the zone cards: radios inside the zone group (the header's language switch also has radios)
    await page
      .getByRole('radiogroup', { name: 'অনুরোধকৃত পরিচালনা অঞ্চল' })
      .getByRole('radio')
      .first()
      .click()
    await expect(
      page
        .getByRole('radiogroup', { name: 'অনুরোধকৃত পরিচালনা অঞ্চল' })
        .getByRole('radio', { checked: true }),
    ).toHaveCount(1)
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
    await page.getByRole('button', { name: 'নতুন গ্যারেজ' }).click()
    await page.getByLabel('নাম (বাংলা)').fill(`পরীক্ষা গ্যারেজ ${banglaTag(tag)}`)
    await page.getByLabel('নাম (ইংরেজি)').fill(`E3 Garage ${tag}`)
    await page.getByLabel('দ্রাঘিমাংশ').fill(String(lon))
    await page.getByLabel('অক্ষাংশ').fill(String(lat))
    await expect(page.getByTestId('ward-note')).toContainText('ওয়ার্ড', { timeout: 15_000 })
    await page.getByRole('button', { name: 'এই গ্যারেজ ব্যবহার করুন' }).click()
    await expect(page.getByText(`পরীক্ষা গ্যারেজ ${banglaTag(tag)}`)).toBeVisible()
    await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

    // 6) drivers: the owner by day, a new person by night
    await expect(page.getByRole('heading', { name: 'চালক', level: 2 })).toBeVisible()
    await page.getByRole('button', { name: 'এই চালককে ব্যবহার করুন' }).click()
    await expect(page.getByRole('list', { name: 'চালক' })).toContainText('মালিক নিজেই চালান')
    await page.getByLabel('কে চালাবেন').selectOption('other')
    await enterPerson(page, nid(), `পরীক্ষা চালক ${banglaTag(tag)}`, true)
    await expect(page.getByRole('list', { name: 'চালক' })).toContainText(
      `পরীক্ষা চালক ${banglaTag(tag)}`,
    )
    await expect(page.getByRole('list', { name: 'চালক' })).toContainText('রাত')
    await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

    // 7) documents
    await expect(page.getByRole('heading', { name: 'নথি', level: 2 })).toBeVisible()
    await page.getByLabel('কাউন্টারের রসিদ নম্বর').fill(`R-${tag}`)
    for (const [key, times] of [
      ['nid_copy', 1],
      ['photo', 2],
      ['signature', 1],
      ['signed_form', 1],
    ] as const) {
      for (let i = 0; i < times; i++) {
        const slot = page.getByTestId(`doc-${key}`)
        await slot.locator('input[type=file]').setInputFiles({
          name: `${key}-${i}.png`,
          mimeType: 'image/png',
          buffer: key === 'signature' ? SIGNATURE : PNG,
        })
        await expect(slot).toContainText(`${toBn(String(i + 1))}টি আপলোড হয়েছে`, {
          timeout: 30_000,
        })
      }
    }
    await page.getByRole('button', { name: 'সংরক্ষণ করে এগিয়ে যান' }).click()

    // 8) review, declaration, submit
    await expect(page.getByRole('heading', { name: 'পর্যালোচনা ও জমা', level: 2 })).toBeVisible()
    await expect(page.getByRole('region', { name: 'মালিক' })).toContainText(ownerName)
    await expect(page.getByRole('region', { name: 'সতর্কতা' })).toContainText('ফিটনেস সনদ')
    const submit = page.getByRole('button', { name: 'আবেদন জমা দিন' })
    await expect(submit).toBeDisabled() // declaration not ticked yet
    await page.getByLabel('আবেদনকারী কাগজের ফরমে ঘোষণাপত্রে স্বাক্ষর করেছেন').check()
    await expect(submit).toBeEnabled({ timeout: 15_000 })
    await submit.click()
    await expect(page).toHaveURL(/\/officer\/applications\/[0-9a-f-]{36}\/submitted$/)
    await expect(page.getByTestId('application-no')).toContainText('APP-')
    await expect(page.getByText(/সিদ্ধান্তের সময়সীমা/)).toBeVisible()

    // 9) the application exists, waiting for the fitness fee (W5.1), with its records created at submit
    const app = (await apiJson(page, 'GET', `/workflow/applications/${draftId}/`)).data as {
      state: string
      sla_due_on: string
      flags: string[]
      vehicle_id: string
      applicant_person_id: string
      documents: unknown[]
    }
    expect(app.state).toBe('FITNESS_FEE_DUE')
    expect(app.sla_due_on).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    expect(app.flags).toContain('MISSING_FITNESS')
    expect(app.vehicle_id).toBeTruthy()
    // five uploads, plus the counter receipt number kept as its own FEE_RECEIPT row (no file)
    expect(app.documents).toHaveLength(6)
    const vehicle = (await apiJson(page, 'GET', `/fleet/vehicles/${app.vehicle_id}/`)).data as {
      status: string
      drivers: Array<{ shift: string }>
      garage: { garage_no: string } | null
    }
    expect(vehicle.status).toBe('DRAFT')
    expect(vehicle.drivers.map((d) => d.shift).sort()).toEqual(['DAY', 'NIGHT'])
    expect(vehicle.garage?.garage_no).toMatch(/^GAR-/)

    // 10) it can no longer be edited as a draft, and the read-only page lists it
    await page.goto(`/officer/applications/drafts/${draftId}/owner`)
    await expect(page).toHaveURL(new RegExp(`/officer/applications/${draftId}$`))
    await expect(page.getByRole('heading', { name: /APP-/ }).first()).toBeVisible()
    await expect(page.getByRole('region', { name: 'সতর্কতা' })).toBeVisible()
    await expect(page.getByRole('region', { name: 'ঘটনাক্রম' })).toContainText('জমা হয়েছে')
  } finally {
    await apiJson(page, 'DELETE', `/iam/users/${me.id}/roles/${assignmentId}/`)
  }
})

test('R1.3: the owner area is the registration area; a changed ward shows a notice and an officer can correct it', async ({
  page,
}) => {
  test.setTimeout(120_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const areas = (await apiJson(page, 'GET', '/geo/lookup/areas/?q=E2E')).data as Array<{
    id: string
    ward: string
  }>
  const wards = (await apiJson(page, 'GET', '/geo/lookup/wards/')).data as Array<{ id: string }>
  const area = areas[0]
  const other = wards.find((w) => w.id !== area?.ward)
  expect(area && other).toBeTruthy()
  const { id, no: application_no } = await submitCounterApplication(page, tag, undefined, {
    present_area: area?.id,
    present_ward: other?.id,
  })
  const detail = (await apiJson(page, 'GET', `/workflow/applications/${id}/`)).data as {
    registration_area: string
    registration_ward: string
    registration_ward_overridden: boolean
  }
  expect(detail.registration_area).toBe(area?.id)
  expect(detail.registration_ward).toBe(other?.id)
  expect(detail.registration_ward_overridden).toBe(true)

  await page.goto(`/officer/applications/${id}`)
  const panel = page.getByRole('region', { name: 'নিবন্ধনের এলাকা' })
  await expect(panel).toContainText('ই-টু-ই পাড়া')
  await expect(panel.getByText('আবেদনকারী ওয়ার্ড বদলেছেন')).toBeVisible()

  // a submitted form waits for the fitness fee and no officer task is open: the screen offers no
  // correction and the API refuses one, even to an officer with approval rights
  const grant = await grantRoles(page, ['cro'])
  try {
    await page.reload()
    await expect(panel).toContainText('ই-টু-ই পাড়া')
    await expect(page.getByRole('button', { name: 'এলাকা সংশোধন' })).toHaveCount(0)
    const early = await apiJson(page, 'POST', `/workflow/applications/${id}/registration-area/`, {
      area: area?.id,
      reason: 'e2e: too early',
    })
    expect(early.status).toBe(403)

    // once the fee is paid and the inspection is booked there is an open task: an officer corrects
    // the area on screen (audited, with a reason)
    await reachInspection(page, { id, no: application_no })
    await page.reload()
    await page.getByRole('button', { name: 'এলাকা সংশোধন' }).click()
    await pickE2eArea(page)
    await page.getByLabel('সংশোধনের কারণ').fill('e2e: ward restored')
    await page.getByRole('button', { name: 'সংশোধন সংরক্ষণ' }).click()
    await expect(panel.getByText('আবেদনকারী ওয়ার্ড বদলেছেন')).toHaveCount(0)
  } finally {
    await revokeRoles(page, grant.me, grant.grants)
  }
})
