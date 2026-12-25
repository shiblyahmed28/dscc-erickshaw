import { randomBytes, randomInt } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'
import { makePng } from './images'

// X6.2 (the X9.1 brief §5 table, the driving row): the whole driving chain — the learner permit
// application, the learner fee, the permit, the exam, a FAIL, the retake, a PASS and the driving
// licence.
//
// The exam is a **scored checklist** (three parts — written, oral and practical), not a list of
// answers: the examiner fills the marks, signs the sheet, and the signed sheet's result becomes
// the attempt. The pass mark of each part is the master setting ``DL_EXAM_PASS_PERCENT``.
//
// The retake wait (``DL_RETAKE_WAIT_DAYS``) is a master setting: a candidate waits it out. The
// spec sets it to zero for the run and puts it back afterwards — the same thing a DSCC
// administrator does when the waiting rule is turned off. The **rule** itself (that a retake is
// refused before the wait is over) is covered by the backend (driving/tests/test_x62_exam.py).
//
// X10.3 (workflows 4 and 8): the licence then gets a traffic case. Its QR leads the officer to the
// licence's profile (the QR resolver's LICENCE path); "File case" there carries the licence as the
// subject, so the holder pays. The fine is paid, the payment is reversed, and the case is FILED
// again (X1.3).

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
      form.append('file', new Blob([bytes], { type: 'image/png' }), 'doc.png')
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

/** The state of the driving application, from the officer's own view. */
async function stateOf(page: Page, id: string): Promise<string> {
  const detail = (await apiJson(page, 'GET', `/workflow/licence-applications/${id}/`)).data as {
    state: string
  }
  return detail.state
}

/** The open invoice of the application (the learner fee, then the licence fee). */
async function openInvoice(page: Page, id: string): Promise<string> {
  const detail = (await apiJson(page, 'GET', `/workflow/licence-applications/${id}/`)).data as {
    invoices: { id: string; status: string }[]
  }
  const due = detail.invoices.find((i) => i.status === 'UNPAID')
  expect(due, 'an unpaid invoice on the application').toBeTruthy()
  return due?.id ?? ''
}

/** The master's own numbers: the pass mark, the attempt cap and the retake wait. */
async function masterSettings(page: Page): Promise<Record<string, number>> {
  const body = (await apiJson(page, 'GET', '/core/settings/')).data as {
    settings?: { key: string; value: unknown }[]
  }
  const out: Record<string, number> = {}
  for (const s of body.settings ?? [])
    if (['DL_EXAM_PASS_PERCENT', 'DL_MAX_ATTEMPTS', 'DL_RETAKE_WAIT_DAYS'].includes(s.key))
      out[s.key] = Number(s.value)
  return out
}

/** Sets a master setting (the e2e officer is a DSCC administrator). */
async function setMaster(page: Page, key: string, value: number): Promise<void> {
  const res = await apiJson(page, 'POST', `/core/settings/${key}/versions/`, {
    value,
    reason: 'X9.1: the driving exam spec',
  })
  expect(res.status, `${key}: ${JSON.stringify(res.data)}`).toBe(201)
}

test('the driving chain: the permit, a failed exam, the retake, the pass and the licence', async ({
  page,
}) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')
  // A NID of exactly ten digits (the rule allows 10, 13 or 17 — apps/core/pii.py): the random
  // part is nine digits, so the whole number is ten.
  const nid = `9${String(randomInt(100_000_000, 999_999_999))}`

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'licence_verification_officer',
    'dl_examiner',
    'dl_issuing_officer',
    'case_officer',
    'finance_officer',
  ])
  let waitBefore = 0
  try {
    const rules = await masterSettings(page)
    const passPercent = rules.DL_EXAM_PASS_PERCENT ?? 60
    expect(passPercent, 'the exam pass mark is a master setting').toBeGreaterThan(0)
    // the wait before a retake is turned off for the run and put back at the end
    waitBefore = rules.DL_RETAKE_WAIT_DAYS ?? 7
    if (waitBefore !== 0) await setMaster(page, 'DL_RETAKE_WAIT_DAYS', 0)

    // ---- the counter enters the learner permit application
    const made = await call<{ id: string; state: string }>(
      page,
      'POST',
      '/driving/counter/applications/',
      {
        applicant: {
          nid,
          name_bn: 'পরীক্ষা চালক',
          name_en: `E2E Driver ${tag}`,
          father_name: 'পরীক্ষা পিতা',
          mother_name: 'পরীক্ষা মাতা',
          date_of_birth: '1990-05-14',
          mobile: `017${String(randomInt(0, 99_999_999)).padStart(8, '0')}`,
        },
        sections: {
          personal: {
            name_bn: 'পরীক্ষা চালক',
            name_en: `E2E Driver ${tag}`,
            father_name: 'পরীক্ষা পিতা',
            mother_name: 'পরীক্ষা মাতা',
            mobile: `017${String(randomInt(0, 99_999_999)).padStart(8, '0')}`,
            email: '',
            blood_group: 'B+',
          },
          address: {
            address: '৪২ নবাবপুর রোড, ঢাকা ১১০০',
            ward: 'ওয়ার্ড ৩২',
            thana: 'পুরান ঢাকা',
            district: 'ঢাকা',
            post_code: '1100',
          },
        },
      },
    )
    const appId = made.id
    // the driving application is the one exception to fee-first: its form opens at once
    expect(made.state).toBe('FORM_OPEN')

    // ---- the papers and the submit (the learner fee is invoiced after the submit)
    const needed = (
      await call<{ required_documents: { key: string; required: boolean }[] }>(
        page,
        'GET',
        `/workflow/licence-applications/${appId}/`,
      )
    ).required_documents.filter((d) => d.required)
    expect(needed.length, 'the driving application asks for its papers').toBeGreaterThan(0)
    const documents: Record<string, string[]> = {}
    for (const doc of needed)
      documents[doc.key] = [await upload(page, '/core/files/', 'APPLICATION_DOC')]
    await call(page, 'POST', `/driving/counter/applications/${appId}/documents/`, { documents })
    await call(page, 'POST', `/driving/counter/applications/${appId}/submit/`)
    // the learner permit fee is a stage of its own (X6.1): the form opens at once and the fee is
    // invoiced after the submit. Its entry state is LICENCE_FEE_DUE (the driving policy's
    // LEARNER_FEE stage — seed_policies._driving_chain).
    await expect.poll(() => stateOf(page, appId), { timeout: 30_000 }).toBe('LICENCE_FEE_DUE')

    // ---- the learner fee: the application moves on to the verification
    await call(page, 'POST', `/finance/invoices/${await openInvoice(page, appId)}/mock-pay/`)
    await expect.poll(() => stateOf(page, appId), { timeout: 60_000 }).toBe('UNDER_VERIFICATION')

    // ---- the licence verification officer approves it
    const review = async () =>
      call<{ task: { id: string } | null; documents: { id: string; status: string }[] }>(
        page,
        'GET',
        `/workflow/licence-applications/${appId}/`,
      )
    for (const doc of (await review()).documents)
      await call(page, 'POST', `/workflow/applications/${appId}/documents/${doc.id}/verify/`, {
        status: 'VERIFIED',
        remarks: '',
      })
    const task = (await review()).task
    expect(task, 'the verification task is open').toBeTruthy()
    await call(page, 'POST', `/workflow/approval-tasks/${task?.id}/approve/`, {
      comment: 'ঠিক আছে',
    })

    // ---- the learner permit is issued
    await expect.poll(() => stateOf(page, appId), { timeout: 60_000 }).toBe('ISSUED')
    const permit = await call<{ licence_no: string; status: string; valid_until: string }>(
      page,
      'GET',
      `/driving/applications/${appId}/permit/`,
    )
    expect(permit.licence_no, 'the learner permit has a number').toBeTruthy()

    // ---- an exam centre with a published slot
    const places = (await apiJson(page, 'GET', '/licensing/appointment-places/')).data as {
      results?: Row[]
    }
    const placeList = Array.isArray(places) ? places : (places.results ?? [])
    let centre = placeList.find((p) =>
      Array.isArray(p.purposes) ? p.purposes.includes('DL_EXAM') : false,
    )
    if (!centre)
      centre = await call<Row>(page, 'POST', '/licensing/appointment-places/', {
        name_bn: `পরীক্ষা কেন্দ্র ${tag}`,
        name_en: `Exam Centre ${tag}`,
        purposes: ['DL_EXAM'],
      })
    // the slots are published here: the spec must not depend on what an earlier run left open
    await call(page, 'POST', '/licensing/appointment-slots/bulk/', {
      place: centre.id,
      date_from: day(1),
      date_to: day(7),
      weekdays: [0, 1, 2, 3, 4, 5, 6],
      times: [{ start: '10:00', end: '12:00' }],
      capacity: 5,
      skip_holidays: true,
    })
    // one of the days published above: an exam after the learner permit ends is refused (X11, I-11).
    // Not `open=1`: with the demonstration setting on it also lists days that have passed.
    const window = `place=${centre.id}&from=${day(1)}&to=${day(7)}&page_size=100`
    const listed = (await apiJson(page, 'GET', `/licensing/appointment-slots/?${window}`)).data as {
      results?: Row[]
    }
    const slots = Array.isArray(listed) ? (listed as Row[]) : (listed.results ?? [])
    const slot = slots.find((s) => s.is_open && Number(s.booked) < Number(s.capacity))
    expect(slot, 'an open exam slot').toBeTruthy()

    // ---- the examiner books the exam
    await call(page, 'POST', `/driving/exam/applications/${appId}/book/`, {
      slot: slot?.id,
      officer_ids: [me],
      note: 'X9.1: the driving exam',
    })
    await expect.poll(() => stateOf(page, appId), { timeout: 30_000 }).toBe('EXAM_SCHEDULED')

    // ---- the score sheet: the examiner fills the marks and signs it, and the signed sheet's
    // result becomes the attempt
    const signSheet = async (
      marks: Record<string, number>,
    ): Promise<{ id: string; result: string }> => {
      const run = await call<Row>(page, 'POST', '/licensing/checklist-runs/', {
        application: appId,
        kind: 'DL_EXAM',
        appointment: null,
      })
      const template = (
        await call<{
          template: { sections: { code: string; items: { code: string }[] }[] }
        }>(page, 'GET', `/licensing/checklist-runs/${run.id}/`)
      ).template
      const answers: Record<string, unknown>[] = []
      for (const section of template.sections)
        for (const item of section.items)
          answers.push({
            item: `${section.code}.${item.code}`,
            number: String(marks[section.code] ?? 0),
          })
      await call(page, 'PUT', `/licensing/checklist-runs/${run.id}/answers/`, { answers })
      const signed = await call<{ result: string }>(
        page,
        'POST',
        `/licensing/checklist-runs/${run.id}/sign/`,
      )
      return { id: run.id, result: signed.result }
    }

    // ---- the first attempt: the practical part fails
    const failedSheet = await signSheet({ written: 80, oral: 70, practical: 10 })
    expect(failedSheet.result).toBe('FAIL')
    await call(page, 'POST', `/driving/exam/applications/${appId}/attempt/`, {
      run: failedSheet.id,
      exam_date: day(0),
    })
    await expect.poll(() => stateOf(page, appId), { timeout: 30_000 }).toBe('EXAM_FAILED')

    const afterFail = await call<{
      state: string
      attempts_made: number
      attempts_left: number
      last_outcome: string
    }>(page, 'GET', `/driving/exam/applications/${appId}/`)
    expect(afterFail.attempts_made).toBe(1)
    expect(afterFail.last_outcome).toBe('FAIL')
    expect(afterFail.attempts_left).toBeGreaterThan(0)

    // ---- the second attempt: every part reaches the pass mark
    const passedSheet = await signSheet({
      written: 90,
      oral: 85,
      practical: passPercent + 10,
    })
    expect(passedSheet.result).toBe('PASS')
    await call(page, 'POST', `/driving/exam/applications/${appId}/attempt/`, {
      run: passedSheet.id,
      exam_date: day(0),
    })
    await expect.poll(() => stateOf(page, appId), { timeout: 30_000 }).toBe('EXAM_PASSED')

    const afterPass = await call<{
      attempts_made: number
      last_outcome: string
    }>(page, 'GET', `/driving/exam/applications/${appId}/`)
    expect(afterPass.attempts_made).toBe(2)
    expect(afterPass.last_outcome).toBe('PASS')

    // ---- the examiner approves the exam stage: the chain moves on to the licence fee
    const examTask = await call<{ task: { id: string } | null }>(
      page,
      'GET',
      `/workflow/licence-applications/${appId}/`,
    )
    expect(examTask.task, 'the exam stage task is open').toBeTruthy()
    await call(page, 'POST', `/workflow/approval-tasks/${examTask.task?.id}/approve/`, {
      comment: 'পরীক্ষায় উত্তীর্ণ',
    })

    // ---- the licence fee, then the issuing officer's decision
    await expect.poll(() => stateOf(page, appId), { timeout: 60_000 }).toBe('LICENCE_FEE_DUE')
    await call(page, 'POST', `/finance/invoices/${await openInvoice(page, appId)}/mock-pay/`)
    await expect.poll(() => stateOf(page, appId), { timeout: 60_000 }).toBe('AWAITING_DECISION')

    const decision = await call<{ task: { id: string } | null }>(
      page,
      'GET',
      `/workflow/licence-applications/${appId}/`,
    )
    expect(decision.task, 'the decision task is open').toBeTruthy()
    await call(page, 'POST', `/workflow/approval-tasks/${decision.task?.id}/approve/`, {
      comment: 'ঠিক আছে',
    })

    // ---- the driving licence is issued: the outcome the whole chain is for
    await expect.poll(() => stateOf(page, appId), { timeout: 90_000 }).toBe('ISSUED')
    const licences = (await apiJson(page, 'GET', '/licensing/licences/')).data as {
      results?: Row[]
    }
    const list = Array.isArray(licences) ? licences : (licences.results ?? [])
    const driving = list.find((l) => (l as { kind?: string }).kind === 'DRIVING')
    expect(driving, 'a driving licence exists').toBeTruthy()
    expect((driving as { licence_no?: string }).licence_no).toBeTruthy()
    // and it is the licence of **this** application (the learner permit is its parent)
    const detail = await call<{
      kind: string
      licence_no: string
      status: string
      source_application: string
      learner_permit: { licence_no: string } | null
    }>(page, 'GET', `/licensing/licences/${driving?.id}/`)
    expect(detail.source_application).toBe(appId)
    expect(detail.status).toBe('ACTIVE')
    expect(detail.learner_permit?.licence_no).toBe(permit.licence_no)

    // ---- workflow 4 and 8: a case from the licence's QR. The QR opens the licence profile,
    // whose "File case" button carries the licence as the subject
    await page.goto(`/officer/licences/${driving?.id}`)
    const fileCase = page.locator(`a[href*="subject=DRIVING_LICENCE&id=${driving?.id}"]`)
    await expect(fileCase, 'the licence profile offers "File case"').toBeVisible({
      timeout: 30_000,
    })
    const opts = await call<{ offences: { offence_code: string }[]; divisions: { id: string }[] }>(
      page,
      'GET',
      '/enforcement/cases/options/',
    )
    const offence = opts.offences[0]?.offence_code
    expect(offence, 'an offence to file').toBeTruthy()
    const filed = await call<{ id: string; status: string }>(page, 'POST', '/enforcement/cases/', {
      subject_type: 'DRIVING_LICENCE',
      subject_id: driving?.id,
      police_division_id: opts.divisions[0]?.id,
      place: 'নবাবপুর রোড',
      notes: `X10.3: the licence QR ${tag}`,
      offence_code: offence,
    })
    expect(filed.status).toBe('FILED')
    const caseInvoice = async () =>
      (
        await call<{ status: string; invoice: { id: string } | null }>(
          page,
          'GET',
          `/enforcement/cases/${filed.id}/`,
        )
      ).invoice?.id ?? ''
    const fine = await caseInvoice()
    expect(fine, 'the case carries its fine invoice').toBeTruthy()
    await call(page, 'POST', `/finance/invoices/${fine}/mock-pay/`)
    const caseStatus = async () =>
      (await call<{ status: string }>(page, 'GET', `/enforcement/cases/${filed.id}/`)).status
    await expect.poll(caseStatus, { timeout: 60_000, intervals: [1000] }).toBe('SETTLED')

    // ---- the fine's payment is reversed: the case is FILED again
    const payments = (
      await call<{ results: { id: string }[] }>(
        page,
        'GET',
        `/finance/payments/?invoice=${fine}&status=SUCCESS`,
      )
    ).results
    expect(payments.length, 'the fine was paid once').toBe(1)
    await call(page, 'POST', `/finance/payments/${payments[0]?.id}/reverse/`, {
      reason: 'X10.3: the bank took the money back',
    })
    await expect.poll(caseStatus, { timeout: 60_000, intervals: [1000] }).toBe('FILED')
  } finally {
    if (waitBefore !== 0) await setMaster(page, 'DL_RETAKE_WAIT_DAYS', waitBefore)
    await revokeRoles(page, me, grants)
  }
})
