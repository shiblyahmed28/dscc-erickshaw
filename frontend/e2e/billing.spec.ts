import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles, submitCounterApplication, taskFor } from './workflow-helpers'

// E10 (P4.1): a counter application raises its invoice (form 100 + registration 10,000 = ৳ ১০,১০০)
// that the receipt number records as paid; the fitness fee (৳ ১,০০০) is invoiced when the
// inspection starts and the inspection cannot be completed until it is paid; the Dues & invoices
// page lists the invoices. Renewal cycles, reminders and OVERDUE are covered by the backend time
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
}

test('the application invoice is paid by the receipt and the fitness fee blocks the inspection', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'verification_officer',
    'police_inspector',
  ])
  try {
    const app = await submitCounterApplication(page, tag)
    const list = (await apiJson(page, 'GET', `/finance/invoices/?search=INV`)).data as {
      results: InvoiceRow[]
    }
    const invoice = list.results.find(
      (i) => i.application_no === app.no && i.kind === 'APPLICATION',
    )
    expect(invoice, 'the application invoice').toBeTruthy()
    expect(invoice?.kind).toBe('APPLICATION')
    // form 100 + registration 10,000 = 10,100, + 15% VAT (no print fees since W0.2)
    expect(invoice?.total).toBe('11615.00')
    expect(invoice?.status).toBe('PAID')
    expect(invoice?.paid_channel).toBe('COUNTER')
    // P4.2: paid_ref is the payment number; the paper receipt number is the payment's reference
    expect(invoice?.paid_ref).toMatch(/^PAY-\d{4}-\d{6}$/)

    // the reviewer step, then the inspection: its fee is invoiced and blocks completion
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      vehicle_id: string
      documents: Array<{ id: string; file: string | null }>
    }
    for (const d of detail.documents.filter((x) => x.file))
      await apiJson(page, 'POST', `/workflow/applications/${app.id}/documents/${d.id}/verify/`, {
        status: 'VERIFIED',
      })
    const reviewer = await taskFor(page, app.no, 'verification_officer')
    expect(
      (await apiJson(page, 'POST', `/workflow/approval-tasks/${reviewer}/approve/`, {})).status,
    ).toBe(200)
    const started = (
      await apiJson(page, 'POST', '/compliance/inspections/', {
        vehicle: detail.vehicle_id,
        kind: 'INITIAL',
        application_id: app.id,
      })
    ).data as {
      id: string
      items: Array<{ code: string }>
      fee: { invoice_id: string; total: string; blocks_completion: boolean } | null
    }
    // fitness fee 1,000 + 15% VAT (R4.1)
    expect(started.fee?.total).toBe('1150.00')
    expect(started.fee?.blocks_completion).toBe(true)
    const results = started.items.map((i) => ({
      item: i.code,
      passed: true,
      measured_value: i.code === 'HORN' ? 38 : i.code === 'SPEED_CONTROLLER' ? 24 : null,
    }))
    await apiJson(page, 'PUT', `/compliance/inspections/${started.id}/results/`, { results })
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

    // the Dues & invoices page lists the invoices (only paid ones here: no overdue vehicle)
    await page.goto('/officer/revenue')
    await page.getByRole('tab', { name: 'সব চালান' }).click()
    await expect(page.getByRole('list', { name: 'সব চালান' })).toContainText(
      invoice?.invoice_no ?? '',
      { timeout: 20_000 },
    )
  } finally {
    await revokeRoles(page, me, grants)
  }
})
