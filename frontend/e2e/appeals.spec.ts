import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import {
  grantRoles,
  issueViaApi,
  revokeRoles,
  submitCounterApplication,
  taskFor,
} from './workflow-helpers'

// E8 (P3.5): a cancellation request is made from a registration, rejected at its final step, the
// rejection letter is generated, the counter files an appeal and the Appeals screens show it. The
// e2e officer is the only staff user, so the rank rule refuses to let the rejecter decide the
// appeal (equal rank): the senior-decides paths (upheld, overturned) are covered by the backend
// tests. The per-NID WARN/BLOCK paths need five registrations or edited rules (rule versions are
// history), so they are covered by the backend tests and concurrency tests, not here.

test('a rejection gets a letter, the counter files an appeal and the rank rule holds', async ({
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
    const registration = await issueViaApi(page, app)

    // a cancellation request from the registration, then rejected at the final step
    const req = await apiJson(page, 'POST', `/fleet/registrations/${registration}/requests/`, {
      type: 'CANCEL',
      reason: 'E8: the vehicle is being scrapped',
    })
    expect(req.status).toBe(201)
    const cancel = req.data as { id: string; application_no: string }
    const officerTask = await taskFor(page, cancel.application_no, 'officer')
    expect(
      (await apiJson(page, 'POST', `/workflow/approval-tasks/${officerTask}/approve/`, {})).status,
    ).toBe(200)
    const approverTask = await taskFor(page, cancel.application_no, 'cro')
    const rejected = await apiJson(
      page,
      'POST',
      `/workflow/approval-tasks/${approverTask}/reject/`,
      {
        reason_bn: 'গাড়িটি এখনও চলাচলের উপযোগী, তাই বাতিল করা হলো না।',
        reason_en: 'The vehicle is still fit for service, so it is not cancelled.',
      },
    )
    expect(rejected.status).toBe(200)

    // the rejection letter is made after the decision (worker); the dates are on the application
    await expect
      .poll(
        async () =>
          (await apiJson(page, 'GET', `/workflow/applications/${cancel.id}/rejection-letter/`))
            .status,
        { timeout: 90_000, intervals: [1000] },
      )
      .toBe(200)
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${cancel.id}/`)).data as {
      state: string
      rejection_notice_due_on: string
      appeal_deadline: string
    }
    expect(detail.state).toBe('REJECTED')
    expect(detail.appeal_deadline > detail.rejection_notice_due_on).toBe(true)
    await page.goto(`/officer/applications/${cancel.id}`)
    await expect(page.getByRole('button', { name: 'প্রত্যাখ্যানের নোটিশের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })

    // the counter files the appeal for the applicant; a second one is refused
    const filed = await apiJson(page, 'POST', `/workflow/applications/${cancel.id}/appeal/`, {
      grounds: 'E8: the owner still uses the vehicle every day.',
    })
    expect(filed.status).toBe(201)
    const appeal = filed.data as { id: string; appeal_no: string }
    expect(appeal.appeal_no).toMatch(/^APL-\d{4}-\d{6}$/)
    expect(
      (
        await apiJson(page, 'POST', `/workflow/applications/${cancel.id}/appeal/`, {
          grounds: 'again',
        })
      ).status,
    ).toBe(409)

    // the Appeals inbox lists it; the rejecter is not senior to themself, so deciding is refused
    await page.goto('/officer/appeals')
    await expect(page.getByRole('link', { name: appeal.appeal_no })).toBeVisible({
      timeout: 20_000,
    })
    await page.getByRole('link', { name: appeal.appeal_no }).click()
    await expect(page.getByText(/উচ্চতর কর্মকর্তা/)).toBeVisible({ timeout: 20_000 })
    const decide = await apiJson(page, 'POST', `/workflow/appeals/${appeal.id}/decide/`, {
      decision: 'UPHELD',
      note: 'E8: the rejecter may not decide their own rejection.',
    })
    expect(decide.status).toBe(422)
    expect((decide.data as { code: string }).code).toBe('APPEAL_RANK_TOO_LOW')
  } finally {
    await revokeRoles(page, me, grants)
  }
})
