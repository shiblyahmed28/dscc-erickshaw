import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'
import {
  applicationDetail,
  grantRoles,
  issueViaApi,
  revokeRoles,
  submitCounterApplication,
  partsMatch,
} from './workflow-helpers'

// E10 (P4.1, moved to the W5.2 billing rules): a counter application has three separate bills.
// The form fee (৳ ১০০, no VAT) is paid by the counter receipt; the fitness fee (৳ ১,০০০ + VAT) is
// due after the submit and an inspection cannot be completed until it is paid; the registration
// fee (৳ ৮,০০০ or ১০,০০০ by the seats, + VAT) is billed only after the countersign. The Dues &
// invoices page lists them. Renewal cycles, reminders and OVERDUE are covered by the backend time
// travel tests (`make simulate-days` for the dev stack).

type InvoiceRow = {
  id: string
  invoice_no: string
  kind: string
  status: string
  total: string
  paid_channel: string
  paid_ref: string
  application_no: string | null
  lines: Array<{ code: string }>
}

async function invoicesOf(page: Page, appNo: string): Promise<InvoiceRow[]> {
  const list = (await apiJson(page, 'GET', '/finance/invoices/?page_size=100')).data as {
    results: InvoiceRow[]
  }
  return list.results.filter((i) => i.application_no === appNo)
}

const withLine = (rows: InvoiceRow[], prefix: string) =>
  rows.find((i) => i.lines.some((l) => l.code.startsWith(prefix)))

async function officer(page: Page) {
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  return grantRoles(page, ['data_entry_operator', 'verification_officer', 'police_inspector'])
}

test('the form fee is paid by the receipt and an unpaid fitness fee blocks the inspection', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const { me, grants } = await officer(page)
  try {
    const app = await submitCounterApplication(page, tag)
    await expect
      .poll(async () => (await applicationDetail(page, app.id)).state, { timeout: 30_000 })
      .toBe('FITNESS_FEE_DUE')

    const bills = await invoicesOf(page, app.no)
    const form = withLine(bills, 'FORM')
    expect(form, 'the form fee invoice').toBeTruthy()
    expect(form?.total).toBe('100.00')
    expect(form?.status).toBe('PAID')
    expect(form?.paid_channel).toBe('COUNTER')
    // P4.2: paid_ref is the payment number; the paper receipt number is the payment's reference
    expect(form?.paid_ref).toMatch(/^PAY-\d{4}-\d{6}$/)
    const fitness = withLine(bills, 'FITNESS')
    expect(fitness?.total).toBe('1150.00') // 1,000 + 15% VAT
    expect(fitness?.status).toBe('UNPAID')
    // the registration fee is not billed yet
    expect(withLine(bills, 'REG_')).toBeUndefined()

    // an inspection uses the fee already raised and cannot be completed until it is paid
    const { vehicle_id } = await applicationDetail(page, app.id)
    const started = (
      await apiJson(page, 'POST', '/compliance/inspections/', {
        vehicle: vehicle_id,
        kind: 'INITIAL',
        application_id: app.id,
      })
    ).data as {
      id: string
      items: Array<{ code: string }>
      fee: { invoice_id: string; total: string; blocks_completion: boolean } | null
    }
    expect(started.fee?.invoice_id, 'not billed twice').toBe(fitness?.id)
    expect(started.fee?.blocks_completion).toBe(true)
    const results = started.items.map((i) => ({
      item: i.code,
      passed: true,
      measured_value: i.code === 'HORN' ? 38 : i.code === 'SPEED_CONTROLLER' ? 24 : null,
    }))
    await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/results/`, { results })
    await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/verification/`, {
      verification: { documents: true, nid: true, chassis: true },
      serial_matches: partsMatch(started),
    })
    const refused = await apiJson(page, 'POST', `/compliance/inspections/${started.id}/complete/`)
    expect(refused.status).toBe(422)
    expect((refused.data as { code: string }).code).toBe('FITNESS_FEE_UNPAID')

    // the inspector pays from the inspection page (test mode), then completion works
    await page.goto(`/officer/fitness/inspections/${started.id}`)
    await expect(page.getByRole('region', { name: 'ফিটনেস ফি' })).toBeVisible({ timeout: 20_000 })
    await page.getByRole('button', { name: 'পরিশোধ (পরীক্ষামূলক)' }).click()
    await expect(
      page.getByRole('region', { name: 'ফিটনেস ফি' }).getByText('পরিশোধিত', { exact: true }),
    ).toBeVisible({ timeout: 20_000 })
    const done = await apiJson(page, 'POST', `/compliance/inspections/${started.id}/complete/`)
    expect(done.status, JSON.stringify(done.data)).toBe(200)

    // the Dues & invoices page lists the invoices
    await page.goto('/officer/revenue')
    await page.getByRole('tab', { name: 'সব চালান' }).click()
    await expect(page.getByRole('list', { name: 'সব চালান' })).toContainText(
      form?.invoice_no ?? '',
      { timeout: 20_000 },
    )
  } finally {
    await revokeRoles(page, me, grants)
  }
})

test('the registration fee is its own invoice, billed after the countersign', async ({ page }) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  const { me, grants } = await officer(page)
  try {
    const app = await submitCounterApplication(page, tag)
    await issueViaApi(page, app)
    const bills = await invoicesOf(page, app.no)
    const registration = withLine(bills, 'REG_')
    const code = registration?.lines.find((l) => l.code.startsWith('REG_'))?.code
    // ৳ ৮,০০০ (two seats) or ৳ ১০,০০০ (four), + 15% VAT; no print fees since W0.2
    expect(registration?.total).toBe(code === 'REG_2P' ? '9200.00' : '11500.00')
    expect(registration?.lines).toHaveLength(1)
    expect(
      new Set([withLine(bills, 'FORM')?.id, withLine(bills, 'FITNESS')?.id, registration?.id]),
    ).toHaveProperty('size', 3)
    expect(bills.every((i) => i.status === 'PAID')).toBe(true)
  } finally {
    await revokeRoles(page, me, grants)
  }
})
