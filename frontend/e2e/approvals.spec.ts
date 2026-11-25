import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import {
  fillInspection,
  grantRoles,
  revokeRoles,
  submitCounterApplication,
} from './workflow-helpers'

// E5 + E7 (P3.2, extended in P3.3 and P3.4): a counter application is submitted through the API, then walked
// through the four default steps (reviewer → inspector → traffic countersigner → approver) in the
// real inbox and review screens. The Inspector step needs a passing inspection (done in the form)
// and the Traffic step countersigns the certificate. The e2e officer has role `admin` (no approval
// rights), so the test temporarily grants it the roles it needs and ends those assignments at the
// end. The final approval issues the registration (E7: plate, Blue Book, signed QR, public verify).
// Persons, vehicles and garages are history and stay: each run adds synthetic rows.

test('a counter application goes through the four approval steps in the inbox to APPROVED', async ({
  page,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'verification_officer',
    'police_inspector',
    'police_countersigner',
    'cro',
    'officer',
  ])

  try {
    const app = await submitCounterApplication(page, tag)

    // The inbox lists the oldest tasks first and e2e runs leave tasks behind, so the task is found
    // through the inbox search (the same API the list uses) and opened from there.
    const openFromInbox = async () => {
      await page.goto('/officer/approvals')
      const rows = (
        (
          await apiJson(
            page,
            'GET',
            `/workflow/approval-tasks/?view=unclaimed&q=${app.no}&page_size=50`,
          )
        ).data as { results: Array<{ id: string }> }
      ).results
      expect(rows.length, `an open task for ${app.no}`).toBeGreaterThan(0)
      await page.goto(`/officer/approvals/${rows[0]?.id}`)
      await expect(page).toHaveURL(/\/officer\/approvals\/[0-9a-f-]{36}$/)
    }
    const approve = async (chassisDecision = false) => {
      await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
      if (chassisDecision) {
        // R3.2: a chassis typed in by hand needs the approver's decision about the DSCC list
        await page.getByRole('radio', { name: 'না, নিজে লেখা হিসেবেই থাকুক' }).check()
        await page.getByLabel('যোগ না করার কারণ').fill('পরীক্ষা: চেসিস তালিকায় যোগ হবে না')
      }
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
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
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

    // 2) inspector: approval is blocked until a PASS inspection exists, then the form is filled
    await openFromInbox()
    await expect(page.getByRole('region', { name: 'অনুমোদনের ধাপ' })).toContainText('2.')
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(
      page.getByRole('alert').filter({ hasText: 'কোনো উত্তীর্ণ ফিটনেস পরিদর্শন' }),
    ).toBeVisible()
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
    await page.getByRole('button', { name: 'পরিদর্শন শুরু করুন' }).click()
    await fillInspection(page, { horn: '38', speed: '24' })
    // the fitness fee is paid before the inspection can be completed (P4.1, test mode)
    await page.getByRole('button', { name: 'পরিশোধ (পরীক্ষামূলক)' }).click()
    await expect(
      page.getByRole('region', { name: 'ফিটনেস ফি' }).getByText('পরিশোধিত', { exact: true }),
    ).toBeVisible({ timeout: 20_000 })
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await openFromInbox()
    await approve()

    // 3) traffic: the certificate must be countersigned (which also approves the task)
    await openFromInbox()
    await expect(page.getByRole('region', { name: 'অনুমোদনের ধাপ' })).toContainText('3.')
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'প্রতিস্বাক্ষর করেনি' })).toBeVisible()
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
    await page.getByRole('button', { name: 'প্রতিস্বাক্ষর ও অনুমোদন করুন' }).click()
    await expect(page.getByText('প্রতিস্বাক্ষর ও অনুমোদন সম্পন্ন').first()).toBeVisible({
      timeout: 20_000,
    })

    // 4) approver: the final step needs the documents verified and the fee paid (both hold)
    await openFromInbox()
    await approve(true)

    // the final approval issues the registration (async subscriber): the application ends ISSUED
    await expect
      .poll(
        async () =>
          (
            (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
              state: string
            }
          ).state,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe('ISSUED')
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
