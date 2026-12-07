import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import {
  apiJson,
  banglaTag,
  CITIZEN_URL,
  deleteKeycloakUser,
  findKeycloakUserId,
  pickE2eArea,
  registerCitizen,
} from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'
import { makePng } from './images'

// X7.1–X7.3 (the X9.1 brief §5 table, the "garage" row): a citizen applies for a garage licence,
// the papers are verified, the site visit is done and scored, the CRO decides, the licence fee is
// paid and the licence is issued. The outcome is the **place**: the garage exists with its licence
// number and the registration's garage picker lists it.

const PNG = makePng(800, 600).toString('base64')

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

async function upload(page: Page, endpoint: string, purpose: string): Promise<string> {
  return page.evaluate(
    async ({ endpoint, purpose, b64 }) => {
      const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
      const token = key
        ? (JSON.parse(sessionStorage.getItem(key) ?? '{}') as { access_token?: string })
            .access_token
        : ''
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))
      const form = new FormData()
      form.append('file', new Blob([bytes], { type: 'image/png' }), 'paper.png')
      form.append('purpose', purpose)
      const res = await fetch(`/api/v1${endpoint}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      })
      if (!res.ok) throw new Error(`upload ${purpose}: ${res.status}`)
      return ((await res.json()) as { id: string }).id
    },
    { endpoint, purpose, b64: PNG },
  )
}

const day = (offset: number) =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(
    new Date(Date.now() + offset * 86_400_000),
  )

test('the garage licence chain: application, visit, decision, fee, licence and the picker', async ({
  page,
  browser,
}) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')
  const garageName = `E2E Garage ${tag}`

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'licence_verification_officer',
    'garage_inspector',
    'cro',
  ])
  const citizenEmail = `gar.${tag}@example.com`
  const citizenContext = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    // ---- the applicant: a citizen with a profile (only a citizen opens a licence application)
    const citizen = await citizenContext.newPage()
    const name = `পরীক্ষা গ্যারেজ মালিক ${banglaTag(tag)}`
    await registerCitizen(citizen, citizenEmail, name)
    await citizen.goto(`${CITIZEN_URL}/citizen/profile`)
    await citizen.getByLabel('এনআইডি নম্বর').fill(String(randomInt(6_000_000_000, 7_999_999_999)))
    await citizen.getByRole('button', { name: 'এগিয়ে যান' }).click()
    await citizen.getByLabel('নাম (বাংলা)').fill(name)
    await citizen.getByLabel('জন্ম তারিখ').fill('1984-07-21')
    await citizen.getByLabel('লিঙ্গ').selectOption('MALE')
    await pickE2eArea(citizen)
    await citizen.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
    await expect(citizen).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })

    type Mine = {
      id: string
      state: string
      invoices: { id: string; status: string }[]
      required_documents: { key: string; required: boolean }[]
    }
    const made = await call<Mine>(citizen, 'POST', '/citizen/licence-applications/', {
      type: 'GARAGE_LICENCE',
    })
    const appId = made.id
    const mine = () => call<Mine>(citizen, 'GET', `/citizen/licence-applications/${appId}/`)
    const payOpen = async () => {
      const open = (await mine()).invoices.find((i) => i.status === 'UNPAID')
      expect(open, 'an unpaid invoice').toBeTruthy()
      await call(page, 'POST', `/finance/invoices/${open?.id}/mock-pay/`)
    }
    await payOpen() // the application fee
    await call(citizen, 'PUT', `/citizen/licence-applications/${appId}/form/`, {
      sections: {
        request: {
          wants_garage: true,
          wants_charging: false,
          ownership: 'OWN',
          ownership_document_no: `DA-${tag}`,
        },
        premises: {
          name_bn: `ই-টু-ই গ্যারেজ ${banglaTag(tag)}`,
          name_en: garageName,
          // a point inside a seeded ward (the pin must fall in the city, X7.1)
          lat: 23.749049,
          lon: 90.424566,
          address: 'বাড়ি ১২, রোড ৩, ধানমন্ডি',
          area: 'ধানমন্ডি',
        },
        garage: { capacity: 12, trade_licence_no: `TL-${tag}` },
        safety: {
          has_fire_extinguishers: true,
          fire_extinguisher_count: 2,
          has_emergency_exit: true,
          battery_storage_arrangement: 'গ্যারেজের পেছনে আলাদা চার্জিং বার্থে ব্যাটারি রাখা হয়',
          battery_disposal_arrangement: 'উৎপাদকের কাছে ফেরত দেওয়ার ব্যবস্থা',
        },
      },
    })
    for (const doc of (await mine()).required_documents.filter((d) => d.required)) {
      await call(citizen, 'POST', `/citizen/licence-applications/${appId}/documents/`, {
        documents: { [doc.key]: [await upload(citizen, '/citizen/files/', 'APPLICATION_DOC')] },
      })
    }
    await call(citizen, 'POST', `/citizen/licence-applications/${appId}/submit/`)

    // ---- DSCC verification: the papers, then the verification task
    type Review = {
      state: string
      task: { id: string } | null
      documents: { id: string; status: string }[]
    }
    const review = () => call<Review>(page, 'GET', `/workflow/licence-applications/${appId}/`)
    for (const doc of (await review()).documents)
      await call(page, 'POST', `/workflow/applications/${appId}/documents/${doc.id}/verify/`, {
        status: 'VERIFIED',
        remarks: '',
      })
    const approve = async (what: string) => {
      const task = (await review()).task
      expect(task, `an open task for ${what}`).toBeTruthy()
      await call(page, 'POST', `/workflow/approval-tasks/${task?.id}/approve/`, {
        comment: 'ঠিক আছে',
      })
    }
    await approve('the verification')

    // ---- the site visit: an appointment on the day, the checklist signed
    const visit = await call(page, 'POST', '/licensing/appointments/', {
      application: appId,
      purpose: 'SITE_VISIT',
      date: day(0),
      location: garageName,
    })
    await call(page, 'POST', `/licensing/appointments/${visit.id}/outcome/`, { status: 'DONE' })
    type Run = {
      id: string
      template: {
        sections: {
          code: string
          items: {
            code: string
            item_type: string
            photo_required: boolean
            target_value?: string
            max_score?: string
          }[]
        }[]
      }
      limits: Record<string, { min?: string; max?: string }>
    }
    const run = await call<Run>(page, 'POST', '/licensing/checklist-runs/', {
      application: appId,
      kind: 'GARAGE_SITE',
      appointment: visit.id,
    })
    const answers: Record<string, unknown>[] = []
    for (const section of run.template.sections)
      for (const item of section.items) {
        const key = `${section.code}.${item.code}`
        const limit = run.limits?.[key]
        answers.push({
          item: key,
          ...(item.item_type === 'YES_NO' ? { yes: true } : {}),
          ...(item.item_type === 'SCORE' ? { number: item.max_score } : {}),
          ...(item.item_type === 'NUMBER'
            ? { number: item.target_value ?? limit?.max ?? limit?.min }
            : {}),
          ...(item.item_type === 'TEXT' ? { text: 'ঠিক আছে' } : {}),
          ...(item.photo_required
            ? { photo: await upload(page, '/core/files/', 'CHECKLIST_PHOTO') }
            : {}),
        })
      }
    await call(page, 'PUT', `/licensing/checklist-runs/${run.id}/answers/`, { answers })
    const signed = await call(page, 'POST', `/licensing/checklist-runs/${run.id}/sign/`)
    expect(signed.result, 'the site checklist passed').toBe('PASS')

    // ---- the visit stage, then the CRO's decision
    await approve('the site visit')
    await approve("the CRO's decision")
    await expect.poll(async () => (await mine()).state, { timeout: 30_000 }).toBe('LICENCE_FEE_DUE')

    // ---- the licence fee, then the issue (the engine issues when the fee is paid)
    await payOpen()
    await expect.poll(async () => (await mine()).state, { timeout: 60_000 }).toBe('ISSUED')

    // ---- the outcome: the place exists with its licence, and the registration picks it
    const garages = (await call<Array<{ id: string; name_en: string }>>(
      page,
      'GET',
      '/workflow/wizard/garages/',
    )) as Array<{ id: string; name_en: string }>
    const list = Array.isArray(garages) ? garages : []
    expect(
      list.some((g) => g.name_en === garageName),
      'the picker lists the new garage',
    ).toBeTruthy()
    const placed = await call<Row[]>(page, 'GET', '/geo/garages/') // not paginated
    const place = placed.find((g) => g.name_en === garageName)
    expect(place?.licence_no, 'the garage carries its licence number').toBeTruthy()

    // ---- cross-cutting: the per-NID limit (NID_LIMIT_GARAGE, BLOCK) now holds the applicant at
    // one garage licence: a second application is refused and nothing is created
    const second = await apiJson(citizen, 'POST', '/citizen/licence-applications/', {
      type: 'GARAGE_LICENCE',
    })
    expect(
      second.status,
      'a second garage licence for the same NID is refused',
    ).toBeGreaterThanOrEqual(400)
    expect(second.status).toBeLessThan(500)
  } finally {
    await page.goto('/officer/')
    await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
    await revokeRoles(page, me, grants)
    await citizenContext.close()
    await deleteKeycloakUser(await findKeycloakUserId(citizenEmail))
  }
})
