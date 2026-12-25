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

// X13.2: the chassis chip at the fitness inspection, with the development simulator (the real
// install through the manufacturer's portal and the other failure reasons are in the backend and
// browser unit tests; the simulator's ``install`` stands in for the manufacturer's install here).
// A genuine chip of the chassis passes; a chip swapped from another chassis fails the inspection,
// freezes the chassis and the owner is told nothing of why.

type Inspection = {
  id: string
  result: string
  defects_summary: string
  chip_check: { required: boolean; result: { outcome: string; reason: string } | null }
}

const TAP = 'ট্যাপের ঠিকানা'
const RUN = 'চিপ যাচাই করুন'

async function simulate(page: Page, body: Record<string, unknown>) {
  const done = await apiJson(page, 'POST', '/tags/simulator/', body)
  expect(done.status, JSON.stringify(done.data)).toBe(200)
  return done.data as Record<string, unknown>
}

async function startInspection(page: Page, applicationId: string) {
  const { vehicle_id } = await applicationDetail(page, applicationId)
  const started = await apiJson(page, 'POST', '/compliance/inspections/', {
    vehicle: vehicle_id,
    kind: 'INITIAL',
    application_id: applicationId,
  })
  expect(started.status, JSON.stringify(started.data)).toBe(201)
  return started.data as { id: string }
}

async function tapOnScreen(page: Page, chip: { id: string }) {
  const { url } = (await simulate(page, { action: 'tap', tag: chip.id })) as { url: string }
  const panel = page.getByTestId('chip-check')
  await panel.getByLabel(TAP).fill(url)
  await panel.getByRole('button', { name: RUN }).click()
}

test('a genuine chip passes the inspection; a swapped chip fails it and freezes the chassis', async ({
  page,
}) => {
  test.setTimeout(420_000)
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'police_inspector',
    'police_countersigner',
  ])
  try {
    const made = (await simulate(page, { action: 'batch', quantity: 2 })) as {
      tags: { id: string; uid: string }[]
    }
    const [own, other] = made.tags as [{ id: string; uid: string }, { id: string; uid: string }]

    // ---- 1) the chassis carries its own chip: the inspector taps it and the inspection passes
    const tag = randomBytes(3).toString('hex')
    const first = await submitCounterApplication(page, tag)
    await reachInspection(page, first)
    await simulate(page, { action: 'install', tag: own.id, chassis: first.chassis_id })
    const good = await startInspection(page, first.id)
    await page.goto(`/officer/fitness/inspections/${good.id}`)
    await fillInspection(page, { horn: '38', speed: '24' })
    await tickInspectionChecks(page)
    const finish = page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' })
    await expect(page.getByTestId('chip-check')).toBeVisible({ timeout: 20_000 })
    await expect(finish, 'a chip that was not tapped is not a pass').toBeDisabled()
    await tapOnScreen(page, own)
    await expect(page.getByText('চিপ আসল এবং এই চেসিসের।')).toBeVisible({ timeout: 20_000 })
    await expect(finish).toBeEnabled()
    await finish.click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    const passed = (await apiJson(page, 'GET', `/compliance/inspections/${good.id}/`))
      .data as Inspection
    expect(passed.result).toBe('PASS')
    expect(passed.chip_check.result?.outcome).toBe('PASS')

    // ---- 2) another chassis, a chip that belongs to nothing here: the inspection fails
    const second = await submitCounterApplication(page, randomBytes(3).toString('hex'))
    await reachInspection(page, second)
    await simulate(page, { action: 'install', tag: other.id, chassis: second.chassis_id })
    const swapped = await startInspection(page, second.id)
    await page.goto(`/officer/fitness/inspections/${swapped.id}`)
    await fillInspection(page, { horn: '38', speed: '24' })
    await tickInspectionChecks(page)
    await expect(page.getByTestId('chip-check')).toBeVisible({ timeout: 20_000 })
    // the inspector taps the first chassis's chip on this chassis (a swapped chip)
    await tapOnScreen(page, own)
    await expect(page.getByTestId('chip-check')).toContainText('ট্যাগটি অন্য কিছুর', {
      timeout: 20_000,
    })
    await expect(page.getByTestId('finish-result').getByText('অনুত্তীর্ণ হবে')).toBeVisible()
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'ত্রুটি নোটিশের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    const failed = (await apiJson(page, 'GET', `/compliance/inspections/${swapped.id}/`))
      .data as Inspection
    expect(failed.result).toBe('FAIL')
    expect(failed.chip_check.result).toMatchObject({
      outcome: 'FAIL',
      reason: 'CONTEXT_MISMATCH',
    })

    // ---- the chassis is frozen; an officer lifts the freeze with a reason
    const frozen = await apiJson(page, 'GET', `/fleet/chassis/${second.chassis_id}/`)
    expect((frozen.data as { frozen_at: string | null }).frozen_at).toBeTruthy()
    const lifted = await apiJson(page, 'POST', `/fleet/chassis/${second.chassis_id}/unfreeze/`, {
      reason: 'X13.2 e2e: the chip was swapped on purpose',
    })
    expect(lifted.status, JSON.stringify(lifted.data)).toBeLessThan(300)

    // ---- 3) the owner is told one neutral line and never the reason (backend tests prove the
    // wording; here the PDF and the staff-only field are the only places the reason appears)
    const notice = await apiJson(
      page,
      'GET',
      `/compliance/inspections/${swapped.id}/defect-notice/`,
    )
    expect(notice.status).toBe(200)
  } finally {
    await revokeRoles(page, me, grants)
  }
})
