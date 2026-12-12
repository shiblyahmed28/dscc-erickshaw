import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'
import {
  applicationDetail,
  fillInspection,
  grantRoles,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
  tickInspectionChecks,
} from './workflow-helpers'

// E6 (P3.3, moved to the W5–W6 flow): fitness fee, booking, then the inspection. A FAIL (horn
// 45 dB) gives a defect notice; re-inspection is OFF by default (Police setting), so the screen
// says why instead of offering it. (The re-inspection path with the setting on is covered by the
// backend: police/tests/test_w6_audit.py.) A passing inspection filled in on screen waits for the
// Traffic Division and is countersigned from the Fitness page. As in E5 the e2e officer is
// granted the roles it needs for the run; the grants are ended at the end.

type Cert = { id: string; status: string; valid_until: string | null; cert_no: string }
type Insp = { id: string; result: string; has_defect_notice: boolean; certificate: Cert | null }

async function startInspection(page: Page, applicationId: string) {
  const { vehicle_id } = await applicationDetail(page, applicationId)
  const started = await apiJson(page, 'POST', '/compliance/inspections/', {
    vehicle: vehicle_id,
    kind: 'INITIAL',
    application_id: applicationId,
  })
  expect(started.status, JSON.stringify(started.data)).toBe(201)
  return started.data as { id: string; items: Array<{ code: string }> }
}

test('a failed inspection gives a defect notice; a passing one is countersigned', async ({
  page,
}) => {
  test.setTimeout(300_000)
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'police_inspector',
    'police_countersigner',
  ])
  try {
    // 1) the horn above the limit: automatic FAIL
    const app = await submitCounterApplication(page, randomBytes(3).toString('hex'))
    await reachInspection(page, app)
    const first = await startInspection(page, app.id)
    const results = first.items.map((i) => ({
      item: i.code,
      passed: true,
      measured_value: i.code === 'HORN' ? 45 : i.code === 'SPEED_CONTROLLER' ? 24 : null,
    }))
    expect(
      (await apiJson(page, 'PUT', `/compliance/inspections/${first.id}/results/`, { results }))
        .status,
    ).toBe(200)
    const failed = (await apiJson(page, 'POST', `/compliance/inspections/${first.id}/complete/`))
      .data as Insp
    expect(failed.result).toBe('FAIL')
    expect(failed.has_defect_notice).toBe(true)
    expect(failed.certificate).toBeNull()
    const notice = await apiJson(page, 'GET', `/compliance/inspections/${first.id}/defect-notice/`)
    expect(notice.status).toBe(200)
    expect((notice.data as { url: string }).url).toContain('http')

    // re-inspection is off by default: the API refuses and the screen says why, with no button
    const again = await apiJson(page, 'POST', `/compliance/inspections/${first.id}/reinspect/`)
    expect(again.status, JSON.stringify(again.data)).toBe(422)
    const refusal = again.data as { code: string; message_bn: string }
    expect(refusal.code).toBe('REINSPECTION_NOT_ALLOWED')
    await page.goto(`/officer/fitness/inspections/${first.id}`)
    await expect(page.getByRole('button', { name: 'ত্রুটি নোটিশের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await expect(page.getByTestId('item-HORN')).toContainText('৪৫')
    await expect(page.getByText(refusal.message_bn)).toBeVisible()
    await expect(page.getByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' })).toHaveCount(0)

    // 2) another vehicle passes, filled in on screen with the inspector's three checks
    const other = await submitCounterApplication(page, randomBytes(3).toString('hex'))
    await reachInspection(page, other)
    const second = await startInspection(page, other.id)
    await page.goto(`/officer/fitness/inspections/${second.id}`)
    await fillInspection(page, { horn: '38', speed: '24' })
    await tickInspectionChecks(page)
    await expect(page.getByText('উত্তীর্ণ হবে')).toBeVisible()
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    const passed = (
      (await apiJson(page, 'GET', `/compliance/inspections/?application=${other.id}`)).data as {
        results: Insp[]
      }
    ).results.find((i) => i.result === 'PASS')
    expect(passed?.certificate?.status).toBe('PENDING_COUNTERSIGN')

    // the Traffic Division countersigns from the Fitness page: valid for a year minus a day
    await page.goto('/officer/fitness')
    await page.getByRole('tab', { name: 'প্রতিস্বাক্ষরের অপেক্ষায়' }).click()
    const row = page.getByRole('listitem').filter({ hasText: passed?.certificate?.cert_no ?? '' })
    await expect(row).toBeVisible({ timeout: 20_000 })
    await row.getByRole('button', { name: 'প্রতিস্বাক্ষর করুন' }).click()
    await expect(page.getByText('সনদ প্রতিস্বাক্ষরিত হয়েছে')).toBeVisible({ timeout: 20_000 })
    const cert = (
      await apiJson(page, 'GET', `/compliance/certificates/${passed?.certificate?.id}/`)
    ).data as Cert
    expect(cert.status).toBe('VALID')
    const until = new Date(`${cert.valid_until}T00:00:00Z`)
    const issued = new Date(until)
    issued.setUTCFullYear(until.getUTCFullYear() - 1)
    issued.setUTCDate(issued.getUTCDate() + 1)
    expect(Math.abs(Date.now() - issued.getTime())).toBeLessThan(2 * 86_400_000)
    await expect
      .poll(
        async () => (await apiJson(page, 'GET', `/compliance/certificates/${cert.id}/pdf/`)).status,
        { timeout: 60_000, intervals: [1000] },
      )
      .toBe(200)
  } finally {
    await revokeRoles(page, me, grants)
  }
})
