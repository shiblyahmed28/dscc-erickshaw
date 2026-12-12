import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'

// W5.2: the form is bought at the counter (cash, then a pay order), a paper form is marked as
// bought outside the system, and the report lists only the paper form. Written against the API
// like channels.spec.ts; not run when it was written, run `make e2e` (after `seed_permissions` and
// `seed_roles --add-missing` so the admin holds `form.mark_legacy_paid`).

const BASIC = { name_bn: 'পরীক্ষা ক্রেতা', name_en: 'E5 Buyer', mobile: '01712344521' }

test('counter cash, pay order and a legacy paper form; only the paper form is in the report', async ({
  page,
}) => {
  test.setTimeout(180_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator'])
  try {
    // cash with a paper receipt: a draft has no number until the fee is recorded
    const draft = await apiJson(page, 'POST', '/workflow/drafts/', { type: 'NEW', basic: BASIC })
    expect(draft.status).toBe(201)
    const cash = draft.data as { id: string; application_no: string }
    expect(cash.application_no).toBe('')
    const sold = await apiJson(page, 'POST', `/workflow/drafts/${cash.id}/sell/`, {
      method: 'COUNTER',
      receipt_no: `R-${tag}`,
    })
    expect(sold.status).toBe(200)
    const bought = sold.data as { application_no: string; state: string }
    expect(bought.state).toBe('FORM_BOUGHT')
    expect(bought.application_no).toMatch(/^APP-\d{4}-\d{6}$/)

    // a pay order
    const second = (await apiJson(page, 'POST', '/workflow/drafts/', { type: 'NEW', basic: BASIC }))
      .data as { id: string }
    const today = new Date().toISOString().slice(0, 10)
    const po = await apiJson(page, 'POST', `/workflow/drafts/${second.id}/sell/`, {
      method: 'PAY_ORDER',
      pay_order: {
        order_no: `PO-${tag}`,
        bank_name: 'Janata Bank',
        bank_branch: 'Motijheel',
        order_date: today,
      },
    })
    expect(po.status).toBe(200)
    expect((po.data as { form_purchase: { source: string } }).form_purchase.source).toBe(
      'PAY_ORDER',
    )

    // a paper form sold before the system: remark required, flag set, reported
    const noRemark = await apiJson(page, 'POST', '/workflow/drafts/legacy/', {
      type: 'NEW',
      basic: BASIC,
      remark: '',
    })
    expect(noRemark.status).toBeGreaterThanOrEqual(400)
    const legacy = await apiJson(page, 'POST', '/workflow/drafts/legacy/', {
      type: 'NEW',
      basic: BASIC,
      remark: `Receipt book ${tag}`,
    })
    expect(legacy.status).toBe(201)
    const paper = legacy.data as { application_no: string; flags: string[] }
    expect(paper.flags).toContain('FORM_FEE_OUTSIDE_SYSTEM')

    const report = (await apiJson(page, 'GET', '/reports/forms-outside-system/')).data as {
      results: Array<{ application_no: string; remark: string }>
    }
    expect(report.results.map((r) => r.application_no)).toContain(paper.application_no)
    expect(report.results.map((r) => r.application_no)).not.toContain(bought.application_no)
  } finally {
    await revokeRoles(page, me, grants)
  }
})
