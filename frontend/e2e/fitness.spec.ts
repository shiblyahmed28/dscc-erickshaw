import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import {
  fillInspection,
  grantRoles,
  payFitnessFee,
  revokeRoles,
  submitCounterApplication,
} from './workflow-helpers'

// E6 (P3.3): a FAIL inspection (horn 45 dB) gives a defect notice and a re-inspection path; the
// re-inspection passes (horn 38 dB), the certificate waits for the Traffic Division and is
// countersigned from the Fitness page. As in E5 the e2e officer is granted the roles it needs for
// the run; the grants are ended at the end. The inspection is linked to a real application.

type Cert = { id: string; status: string; valid_until: string | null; cert_no: string }
type Insp = { id: string; result: string; has_defect_notice: boolean; certificate: Cert | null }

test('a failed inspection is repaired, re-inspected, passed and countersigned', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'police_inspector',
    'police_countersigner',
  ])
  try {
    const app = await submitCounterApplication(page, tag)
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      vehicle_id: string
    }

    // first inspection through the API with the horn above the limit: automatic FAIL
    const started = await apiJson(page, 'POST', '/compliance/inspections/', {
      vehicle: detail.vehicle_id,
      kind: 'INITIAL',
      application_id: app.id,
    })
    expect(started.status).toBe(201)
    const first = started.data as {
      id: string
      items: Array<{ code: string }>
      fee?: { invoice_id: string } | null
    }
    await payFitnessFee(page, first)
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

    // the defect notice link works, and the form shows a completed failed inspection
    const notice = await apiJson(page, 'GET', `/compliance/inspections/${first.id}/defect-notice/`)
    expect(notice.status).toBe(200)
    expect((notice.data as { url: string }).url).toContain('http')
    await page.goto(`/officer/fitness/inspections/${first.id}`)
    await expect(page.getByRole('button', { name: 'ত্রুটি নোটিশের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await expect(page.getByTestId('item-HORN')).toContainText('৪৫')

    // re-inspection after the repair: passes with the horn at 38 dB
    await page.getByRole('button', { name: 'পুনঃপরিদর্শন শুরু করুন' }).click()
    await expect(page).toHaveURL(/\/officer\/fitness\/inspections\/[0-9a-f-]{36}$/)
    await fillInspection(page, { horn: '38', speed: '24' })
    await expect(page.getByText('উত্তীর্ণ হবে')).toBeVisible()
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    const inspections = (
      (await apiJson(page, 'GET', `/compliance/inspections/?application=${app.id}`)).data as {
        results: Insp[]
      }
    ).results
    const passed = inspections.find((i) => i.result === 'PASS')
    expect(passed?.certificate?.status).toBe('PENDING_COUNTERSIGN')
    expect(inspections.filter((i) => i.result === 'FAIL')).toHaveLength(1)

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
    const pdf = await apiJson(page, 'GET', `/compliance/certificates/${cert.id}/pdf/`)
    expect(pdf.status).toBe(200)
  } finally {
    await revokeRoles(page, me, grants)
  }
})
