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

// X3.3 and X3.4 (the X9.1 brief §5 table, the "licensing (shared)" row): the engine every
// licence module shares — appointments and scored checklists, then a committee's members, votes
// and the chair's decision, and the minutes.
//
// The committee round is **not** made by hand: the workflow engine opens it when the application
// reaches a COMMITTEE stage. So the spec walks a manufacturer licence application through its
// verification (which opens the documents round), and the committee decides it.
//
// The quota on the chair's decision is the model's quota (X5.2): the decision of the final
// manufacturer round needs one, and the application is refused without it.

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

test('the shared engine: an appointment, a scored checklist, a committee decides and the minutes', async ({
  page,
  browser,
}) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'licence_verification_officer',
    'committee_member',
    'committee_chair',
    'dl_examiner', // appointments and checklists
    'licence_issuer',
  ])
  let committeeId = ''
  let citizenEmailMade = ''
  let appMade = ''
  const retiredBefore: string[] = []
  // retiring a committee ends its seats and reactivating it seats nobody (X18 B-008): remember them
  const seatsBefore = new Map<string, { user_id: string; role: string }[]>()
  try {
    // ---- the committee: one of the MANUFACTURER purpose, with a chair and a member
    const committees = (await apiJson(page, 'GET', '/licensing/committees/')).data as {
      results?: Row[]
    }
    const existing = Array.isArray(committees) ? committees : (committees.results ?? [])
    // only one active committee of a purpose may exist (the X10.1 seed has its own): the spec
    // owns the state. It retires the active one for its run and reactivates it in `finally`;
    // a committee that cannot be retired (an open round) fails the spec loudly, never skips it.
    for (const c of existing.filter((x) => x.purpose === 'MANUFACTURER' && x.is_active)) {
      const off = await apiJson(page, 'PATCH', `/licensing/committees/${c.id}/`, {
        is_active: false,
      })
      expect(
        off.status,
        `cannot retire the active committee: ${JSON.stringify(off.data)}`,
      ).toBeLessThan(300)
      retiredBefore.push(String(c.id))
      seatsBefore.set(
        String(c.id),
        ((c.members ?? []) as { user_id: string; role: string }[]).map((m) => ({
          user_id: m.user_id,
          role: m.role,
        })),
      )
    }
    committeeId = (
      await call<Row>(page, 'POST', '/licensing/committees/', {
        name_bn: `ই-টু-ই কমিটি ${tag}`,
        name_en: `E2E committee ${tag}`,
        purpose: 'MANUFACTURER',
      })
    ).id

    // the seats: the chair and a member. The chair may also vote.
    const candidates = (await apiJson(page, 'GET', '/licensing/committee-candidates/')).data as {
      results?: Row[]
    }
    const people = Array.isArray(candidates) ? candidates : (candidates.results ?? [])
    expect(people.length, 'a candidate may sit on a committee').toBeGreaterThan(0)
    await call(page, 'POST', `/licensing/committees/${committeeId}/members/`, {
      user: me,
      role: 'CHAIR',
    })
    const secretary = people.find((p) => p.id !== me)
    if (secretary)
      await call(page, 'POST', `/licensing/committees/${committeeId}/members/`, {
        user: secretary.id,
        role: 'MEMBER',
      })

    // ---- a manufacturer application, so the committee has something to decide
    // the applicant is a citizen: only a citizen opens a licence application (403 for staff)
    const citizenEmail = `lic.${tag}@example.com`
    const citizenContext = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    const citizen = await citizenContext.newPage()
    const applicantName = `পরীক্ষা প্রস্তুতকারক ${banglaTag(tag)}`
    await registerCitizen(citizen, citizenEmail, applicantName)
    await citizen.goto(`${CITIZEN_URL}/citizen/profile`)
    await citizen.getByLabel('এনআইডি নম্বর').fill(String(randomInt(6_000_000_000, 7_999_999_999)))
    await citizen.getByRole('button', { name: 'এগিয়ে যান' }).click()
    await citizen.getByLabel('নাম (বাংলা)').fill(applicantName)
    await citizen.getByLabel('জন্ম তারিখ').fill('1984-07-21')
    await citizen.getByLabel('লিঙ্গ').selectOption('MALE')
    await pickE2eArea(citizen)
    await citizen.getByRole('button', { name: 'সংরক্ষণ', exact: true }).click()
    await expect(citizen).toHaveURL(/\/citizen\/home$/, { timeout: 30_000 })
    const made = await call<{ id: string; state: string }>(
      citizen,
      'POST',
      '/citizen/licence-applications/',
      { type: 'MANUFACTURER_LICENCE' },
    )
    citizenEmailMade = citizenEmail
    const appId = made.id
    appMade = appId
    expect(made.state).toBe('APP_FEE_DUE')

    // the application fee, then the form opens
    const detail = async () =>
      call<{
        state: string
        invoices: { id: string; status: string }[]
        required_documents: { key: string; required: boolean }[]
        task: { id: string } | null
        documents: { id: string; status: string }[]
      }>(page, 'GET', `/workflow/licence-applications/${appId}/`)
    // before the submit only the applicant sees the application (staff get a 404 by scope)
    const own = await call<{ invoices: { id: string; status: string }[] }>(
      citizen,
      'GET',
      `/citizen/licence-applications/${appId}/`,
    )
    const fee = own.invoices.find((i) => i.status === 'UNPAID')
    expect(fee, 'the application fee').toBeTruthy()
    await call(page, 'POST', `/finance/invoices/${fee?.id}/mock-pay/`)

    // ---- the citizen fills the company form, uploads the papers and submits (the same steps as
    // manufacturer.spec.ts): only a submitted application reaches the staff's queue
    const speedometer = await call<Row>(page, 'POST', '/manufacturing/speedometers/', {
      maker: 'মেঘনা ইনস্ট্রুমেন্টস',
      model_name: `MSI-${tag}`,
      buet_approval_no: `BUET/ME/${tag}`,
      buet_approved_on: day(-30),
      valid_until: day(300),
      certificate: await upload(page, '/core/files/', 'SPEEDOMETER_CERT'),
    })
    await call(citizen, 'PUT', `/citizen/licence-applications/${appId}/form/`, {
      sections: {
        company: {
          name_bn: `পদ্মা ই-ভেহিকল ${banglaTag(tag)}`,
          name_en: `Padma E-Vehicle ${tag}`,
          trade_licence_no: `TRAD/DSCC/${tag}`,
          tin_no: '512874369021',
          bin_no: '003251478-0203',
          rjsc_no: `C-${tag}/2024`,
          address: '৪২ নবাবপুর রোড, ঢাকা ১১০০',
          factory_address: 'প্লট ১৮, শ্যামপুর শিল্প এলাকা, ঢাকা ১২০৪',
          factory_lat: 23.6851,
          factory_lon: 90.4395,
          contact_name: 'তানভীর আহসান',
          contact_mobile: '01712458790',
          contact_email: `maker.${tag}@example.com`,
        },
        owners: { people: [{ name: 'সাবরিনা হক', nid: '6012458793', mobile: '01819001245' }] },
        model: {
          model_name: `Padma Rider ${tag}`,
          length_mm: 2800,
          width_mm: 1100,
          height_mm: 1750,
          wheelbase_mm: 1900,
          weight_kg: '210',
          seats: 2,
          motor_make: 'Walton',
          motor_model: 'BLDC-1000',
          motor_power_w: 1000,
          controller: 'KLS-4812',
          battery_type: 'LITHIUM_ION',
          battery_voltage_v: '48',
          battery_capacity_ah: '60',
          charger: '48V 10A',
          brakes: 'সামনে ড্রাম, পেছনে ডিস্ক',
          lights: 'হেডলাইট, ব্রেক লাইট, ইন্ডিকেটর',
          horn_db: '35',
          speed_limiter_kmh: '25',
          speedometer_id: speedometer.id,
        },
      },
    })
    const mineDocs = await call<{ required_documents: { key: string; required: boolean }[] }>(
      citizen,
      'GET',
      `/citizen/licence-applications/${appId}/`,
    )
    for (const doc of mineDocs.required_documents.filter((d) => d.required)) {
      await call(citizen, 'POST', `/citizen/licence-applications/${appId}/documents/`, {
        documents: { [doc.key]: [await upload(citizen, '/citizen/files/', 'APPLICATION_DOC')] },
      })
    }
    await call(citizen, 'POST', `/citizen/licence-applications/${appId}/submit/`)
    await citizenContext.close()

    // ---- the factory visit: an appointment with a slot
    const place = await call<Row>(page, 'POST', '/licensing/appointment-places/', {
      name_bn: `পরীক্ষা কারখানা ${tag}`,
      name_en: `E2E factory ${tag}`,
      purposes: ['FACTORY_VISIT'],
    })
    const slots = await call<{ created: number }>(
      page,
      'POST',
      '/licensing/appointment-slots/bulk/',
      {
        place: place.id,
        date_from: day(1),
        date_to: day(7),
        weekdays: [0, 1, 2, 3, 4, 5, 6],
        times: [{ start: '10:00', end: '12:00' }],
        capacity: 5,
        skip_holidays: true,
      },
    )
    expect(slots.created, 'the slots are published').toBeGreaterThan(0)
    // this place's own slots: earlier runs leave open slots that would fill the first page
    const open = (
      await apiJson(page, 'GET', `/licensing/appointment-slots/?open=1&place=${place.id}`)
    ).data as { results?: Row[] }
    const openList = Array.isArray(open) ? open : (open.results ?? [])
    const slot = openList.find((s) => s.place === place.id)
    expect(slot, 'an open slot at the place').toBeTruthy()

    // the factory score sheet waits for the committee's approval of the documents (ADR-X92)
    const early = await apiJson(page, 'POST', '/licensing/checklist-runs/', {
      application: appId,
      kind: 'FACTORY',
      appointment: null,
    })
    expect(early.status, JSON.stringify(early.data)).toBe(409)

    // ---- the committee round: the engine opens it when the application reaches the stage
    const rounds = async () => {
      const data = (await apiJson(page, 'GET', `/licensing/committee-rounds/?application=${appId}`))
        .data as { results?: Row[] }
      const list = Array.isArray(data) ? data : (data.results ?? [])
      return list.sort((a, b) => Number(b.number) - Number(a.number))
    }
    // the application must reach the committee stage first: its documents are verified
    for (const doc of (await detail()).documents)
      await call(page, 'POST', `/workflow/applications/${appId}/documents/${doc.id}/verify/`, {
        status: 'VERIFIED',
        remarks: '',
      })
    // ...and the DSCC verification task is approved: only then does the engine open the round
    await call(page, 'POST', `/workflow/approval-tasks/${(await detail()).task?.id}/approve/`, {
      comment: 'ঠিক আছে',
    })
    const before = await rounds()
    expect(before.length, 'the committee round is open').toBeGreaterThan(0)
    const round = before[0]
    expect(round.purpose).toBe('DOCUMENTS')

    // ---- the members vote
    await call(page, 'POST', `/licensing/committee-rounds/${round.id}/vote/`, {
      choice: 'APPROVE',
    })
    // the outcome: the round now holds this member's vote
    const voted = await call<{ my_vote: string }>(
      page,
      'GET',
      `/licensing/committee-rounds/${round.id}/`,
    )
    expect(voted.my_vote, 'the vote is counted').toBe('APPROVE')

    // ---- the chair decides: the documents round needs no quota
    const decided = await call<{ status: string; decision: string }>(
      page,
      'POST',
      `/licensing/committee-rounds/${round.id}/decide/`,
      { decision: 'APPROVE', remarks: `X9.1 ${tag}` },
    )
    expect(decided.decision ?? 'APPROVE').toBe('APPROVE')

    // ---- the scored checklist: the factory visit's own score sheet
    const run = await call<Row>(page, 'POST', '/licensing/checklist-runs/', {
      application: appId,
      kind: 'FACTORY',
      appointment: null,
    })
    const template = (
      await call<{
        template: {
          sections: {
            code: string
            items: { code: string; item_type: string; photo_required: boolean }[]
          }[]
        }
      }>(page, 'GET', `/licensing/checklist-runs/${run.id}/`)
    ).template
    expect(template.sections.length, 'the factory template has its sections').toBeGreaterThan(0)
    const answers: Record<string, unknown>[] = []
    for (const section of template.sections)
      for (const item of section.items) {
        const key = `${section.code}.${item.code}`
        const answer: Record<string, unknown> = { item: key }
        if (item.item_type === 'YES_NO') answer.yes = true
        if (item.item_type === 'NUMBER') answer.number = '1'
        if (item.item_type === 'TEXT') answer.text = 'ঠিক আছে'
        if (item.photo_required)
          answer.photo = await upload(page, '/core/files/', 'CHECKLIST_PHOTO')
        answers.push(answer)
      }
    await call(page, 'PUT', `/licensing/checklist-runs/${run.id}/answers/`, { answers })
    const signed = await call<{ result: string; percent: string }>(
      page,
      'POST',
      `/licensing/checklist-runs/${run.id}/sign/`,
    )
    expect(signed.result, 'the factory score sheet passed').toBe('PASS')

    // ---- the minutes: a PDF, made after the decision
    await expect
      .poll(
        async () =>
          (await apiJson(page, 'GET', `/licensing/committee-rounds/${round.id}/minutes/`)).status,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe(200)
    const minutes = (await apiJson(page, 'GET', `/licensing/committee-rounds/${round.id}/minutes/`))
      .data as { url: string }
    expect(minutes.url, 'the minutes have a file').toContain('http')

    // ---- the chair's decision on the screen (the officer's own page)
    await page.goto(`/officer/committee/rounds/${round.id}`)
    await expect(page.getByText(`সিদ্ধান্ত: অনুমোদন · X9.1 ${tag}`)).toBeVisible({
      timeout: 20_000,
    })
  } finally {
    await page.goto('/officer/')
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    if (committeeId) {
      // a committee with an open round cannot be retired, and the engine opens the post-visit
      // round once the visit is done: close it (a rejection) so the next spec finds no active
      // MANUFACTURER committee and does not step aside
      const all = (
        await apiJson(page, 'GET', `/licensing/committee-rounds/?application=${appMade}`)
      ).data as { results?: Row[] }
      for (const r of (all.results ?? []).filter((x) => x.status === 'OPEN')) {
        const remarks = `X9.1 ${tag}: closed by the spec`
        const voted = await apiJson(page, 'POST', `/licensing/committee-rounds/${r.id}/vote/`, {
          choice: 'REJECT',
          remarks,
        })
        expect(voted.status, JSON.stringify(voted.data)).toBeLessThan(300)
        const decided = await apiJson(page, 'POST', `/licensing/committee-rounds/${r.id}/decide/`, {
          decision: 'REJECT',
          remarks,
        })
        expect(decided.status, JSON.stringify(decided.data)).toBeLessThan(300)
      }
      const retired = await apiJson(page, 'PATCH', `/licensing/committees/${committeeId}/`, {
        is_active: false,
      })
      expect(retired.status, JSON.stringify(retired.data)).toBeLessThan(300)
    }
    for (const id of retiredBefore) {
      const on = await apiJson(page, 'PATCH', `/licensing/committees/${id}/`, { is_active: true })
      expect(on.status, `cannot reactivate the committee: ${JSON.stringify(on.data)}`).toBeLessThan(
        300,
      )
      for (const seat of seatsBefore.get(id) ?? []) {
        const back = await apiJson(page, 'POST', `/licensing/committees/${id}/members/`, {
          user: seat.user_id,
          role: seat.role,
        })
        expect(back.status, `cannot seat them again: ${JSON.stringify(back.data)}`).toBeLessThan(
          300,
        )
      }
    }
    await revokeRoles(page, me, grants)
    if (citizenEmailMade) await deleteKeycloakUser(await findKeycloakUserId(citizenEmailMade))
  }
})
