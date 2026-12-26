import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson, APPROVE_BUTTON, openFolderTab } from './helpers'
import { pdfText, portraitImages } from './pdf-images'
import {
  approveGarage,
  fillInspection,
  grantRoles,
  payStageInvoice,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
  tickInspectionChecks,
} from './workflow-helpers'

// E5 + E7 (P3.2, extended in P3.3, P3.4 and moved to the W5–W7 flow): a counter application is
// submitted through the API, pays the fitness fee and books an inspection, then its four officer
// steps (inspector → Traffic countersigner → DSCC verification → CRO) are done in the real inbox
// and review screens. The inspection step needs a passing inspection (filled in on screen), the
// countersign step countersigns the certificate, the registration fee is paid between them and
// DSCC verification, which needs the documents verified. The e2e officer has no approval rights of
// its own, so the test temporarily grants it the roles it needs and ends those assignments at the
// end. The final approval issues the registration (E7: plate, Blue Book, QR); collection by
// one-time code (W7.2) stays open.
// Persons, vehicles and garages are history and stay: each run adds synthetic rows.

test('a counter application goes through the officer steps in the inbox to issuance', async ({
  page,
}) => {
  test.setTimeout(420_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'officer',
    'police_inspector',
    'police_countersigner',
    'cro',
  ])

  try {
    const app = await submitCounterApplication(page, tag)
    await reachInspection(page, app) // fitness fee, booking, police confirmation

    // The inbox lists the oldest tasks first and e2e runs leave tasks behind, so the task is found
    // through the inbox search (the same API the list uses) and opened from there. A step's task
    // appears when the step before it is done, so the search waits for the one of this role.
    const openFromInbox = async (role: string) => {
      await page.goto('/officer/approvals')
      let task = ''
      await expect
        .poll(
          async () => {
            const rows = (
              (
                await apiJson(
                  page,
                  'GET',
                  `/workflow/approval-tasks/?view=unclaimed&q=${app.no}&page_size=50`,
                )
              ).data as { results: Array<{ id: string; step: { role_code: string } }> }
            ).results
            task = rows.find((r) => r.step.role_code === role)?.id ?? ''
            return task
          },
          { timeout: 60_000, intervals: [1000], message: `an open ${role} task for ${app.no}` },
        )
        .not.toBe('')
      await page.goto(`/officer/approvals/${task}`)
      await expect(page).toHaveURL(/\/officer\/approvals\/[0-9a-f-]{36}$/)
    }
    const cancelDecision = () =>
      page
        .getByRole('region', { name: 'সিদ্ধান্ত' })
        .getByRole('button', { name: 'বাতিল', exact: true })
        .click()
    const approve = async () => {
      await page.getByRole('button', { name: APPROVE_BUTTON }).click()
      await page.getByLabel('মন্তব্য (ঐচ্ছিক)').fill('পরীক্ষা অনুমোদন')
      await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
      await expect(page.getByText('অনুমোদিত', { exact: true }).first()).toBeVisible({
        timeout: 15_000,
      })
    }

    // 1) inspector: approval is blocked until a PASS inspection exists, then the form is filled
    await openFromInbox('police_inspector')
    await expect(page.getByRole('heading', { name: app.no, level: 2 })).toBeVisible()
    await page.getByRole('button', { name: APPROVE_BUTTON }).click()
    await expect(
      page.getByRole('alert').filter({ hasText: 'কোনো উত্তীর্ণ ফিটনেস পরিদর্শন' }),
    ).toBeVisible()
    await cancelDecision()
    await page.getByRole('button', { name: 'পরিদর্শন শুরু করুন' }).click()
    await fillInspection(page, { horn: '38', speed: '24' })
    await tickInspectionChecks(page)
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await openFromInbox('police_inspector')
    await approve()

    // 2) Traffic: the certificate must be countersigned (which also approves the task)
    await openFromInbox('police_countersigner')
    await page.getByRole('button', { name: APPROVE_BUTTON }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'প্রতিস্বাক্ষর করেনি' })).toBeVisible()
    await cancelDecision()
    await page.getByRole('button', { name: 'প্রতিস্বাক্ষর ও অনুমোদন করুন' }).click()
    await expect(page.getByText('প্রতিস্বাক্ষর ও অনুমোদন সম্পন্ন').first()).toBeVisible({
      timeout: 20_000,
    })

    // the registration fee is now due; paying it opens DSCC verification
    await payStageInvoice(page, app)

    // 3) DSCC verification: the gate blocks approval until every document is verified
    await openFromInbox('officer')
    await page.getByRole('button', { name: APPROVE_BUTTON }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'নথি যাচাই' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeDisabled()
    await cancelDecision()
    const verify = page.getByRole('button', { name: 'যাচাই করুন', exact: true })
    await openFolderTab(page, 'নথিপত্র', verify.first()) // City File keeps the documents in a tab
    await expect(verify.first()).toBeVisible({ timeout: 15_000 }) // the application has loaded
    const total = await verify.count()
    expect(total).toBeGreaterThanOrEqual(4) // NID copy, two photos, signed form
    for (let i = 0; i < total; i++) await verify.nth(i).click()
    await expect(page.getByText('যাচাইকৃত', { exact: true })).toHaveCount(total, { timeout: 20_000 })
    await expect(page.getByRole('alert').filter({ hasText: 'অনুমোদনের আগে প্রয়োজন' })).toHaveCount(
      0,
      { timeout: 15_000 },
    )
    await approve()

    // 4) CRO: the final decision (the fee is paid, the documents verified, the garage approved)
    await approveGarage(page, app.id)
    await openFromInbox('cro')
    await approve()

    // the final approval issues the registration (async subscriber)
    await expect
      .poll(
        async () =>
          (
            (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
              state: string
            }
          ).state,
        { timeout: 90_000, intervals: [1000] },
      )
      .toBe('READY_FOR_COLLECTION')
    const flow = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/tracker/`)).data as {
      steps: Array<{ code: string; status: string; role_code: string }>
    }
    const officerSteps = flow.steps.filter((s) =>
      ['police_inspector', 'police_countersigner', 'officer', 'cro'].includes(s.role_code),
    )
    expect(officerSteps.map((s) => s.status)).toEqual(['DONE', 'DONE', 'DONE', 'DONE'])
    // only the handover to the owner is left, and only its one-time code can finish it
    expect(flow.steps.filter((s) => s.status !== 'DONE').map((s) => s.code)).toEqual(['COLLECTION'])
    const timeline = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/timeline/`))
      .data as Array<{ event: string }>
    expect(timeline.map((e) => e.event)).toEqual(expect.arrayContaining(['APPROVED', 'ISSUED']))

    // E7 (P3.4): the registration, its documents and the public verify answer
    const regs = (await apiJson(page, 'GET', `/fleet/registrations/?application=${app.id}`))
      .data as {
      results: Array<{
        id: string
        registration_no: string
        plate_no_bn: string
        status_word: string
        qr_url: string
        valid_until: string
        documents: { plate: boolean; blue_book: boolean }
      }>
    }
    const reg = regs.results[0]
    expect(reg?.registration_no).toMatch(/^DSCC-ER-\d{4}-\d{6}$/)
    expect(reg?.plate_no_bn).toMatch(/^ঢাকা দক্ষিণ-.+-[০-৯]{4,}$/)
    expect(reg?.status_word).toBe('VALID')
    await expect
      .poll(
        async () =>
          (
            (await apiJson(page, 'GET', `/fleet/registrations/${reg?.id}/`)).data as {
              documents: { plate: boolean; blue_book: boolean }
            }
          ).documents.blue_book,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe(true)
    // X17: the photo uploaded with the application is on the printed registration card
    const card = await apiJson(page, 'GET', `/fleet/registrations/${reg?.id}/card-status/`)
    expect(card.data).toMatchObject({ has_photo: true, can_print: true })
    const printed = await apiJson(page, 'POST', `/fleet/registrations/${reg?.id}/print-card/`)
    expect(printed.status, JSON.stringify(printed.data)).toBe(201)
    const cardPdf = await pdfText(page, (printed.data as { url: string }).url)
    expect(cardPdf.startsWith('%PDF-')).toBe(true)
    expect(portraitImages(cardPdf)).toBeGreaterThan(0)
    // R2.2: the QR is an opaque login-only link; the old public verify page is gone (410)
    const qrPath = new URL(reg?.qr_url ?? '').pathname
    expect(qrPath).toMatch(/^\/q\/[A-Za-z0-9_-]{22}$/)
    const gone = await apiJson(page, 'GET', `/public/verify/${qrPath.slice(3)}/`)
    expect(gone.status).toBe(410)
    const resolved = (await apiJson(page, 'GET', `/qr/${qrPath.slice(3)}/resolve/`)).data as {
      result: string
      path: string
    }
    expect(resolved.result).toBe('OK')
    expect(resolved.path).toMatch(/^\/vehicles\//)
    await page.goto(`/officer/applications/${app.id}`)
    await expect(page.getByTestId('plate')).toContainText(reg?.plate_no_bn ?? '', {
      timeout: 20_000,
    })
  } finally {
    await revokeRoles(page, me, grants)
  }
})
