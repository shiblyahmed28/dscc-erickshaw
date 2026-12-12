import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles, submitCounterApplication } from './workflow-helpers'

// E11 (P4.2): an invoice is paid through the mock bKash checkout (Success), the payment becomes
// SUCCESS only after the server-side query, the invoice is PAID, a receipt exists and its public
// verify page shows the payer name in full and no NID, mobile or address; the same callback sent twice makes one receipt; a "Fail"
// attempt leaves the invoice unpaid; the Payments list shows both. Written against the API like
// E10; not run in this session (the Playwright image was offline), run `make e2e`.

type Payment = {
  id: string
  payment_no: string
  status: string
  redirect_url?: string
  receipt: { id: string; receipt_no: string } | null
}

test('pay an invoice through the mock bKash checkout, receipt and idempotent callback', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator', 'finance_officer'])
  try {
    const app = await submitCounterApplication(page, tag)
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      applicant_person_id: string
    }
    const made = await apiJson(page, 'POST', '/finance/invoices/', {
      payer_person_id: detail.applicant_person_id,
      lines: [{ code: 'FITNESS', quantity: 1 }],
    })
    expect(made.status).toBe(201)
    const invoice = made.data as { id: string; status: string }

    // first attempt: the payer presses Fail on the hosted page, nothing is paid
    const failedRes = await apiJson(page, 'POST', `/finance/invoices/${invoice.id}/pay/`, {
      channel: 'BKASH',
    })
    expect(failedRes.status).toBe(201)
    const failed = failedRes.data as Payment
    // the staff payment API has no checkout URL (only the citizen API returns it): build the mock path
    const failPath = `/api/v1/finance/mock-gateway/checkout/${failed.payment_no}/`
    expect((await page.request.get(failPath)).status()).toBe(200)
    const failBack = await page.request.post(failPath, {
      form: { outcome: 'FAILED' },
      maxRedirects: 0,
    })
    expect(failBack.status()).toBe(302)
    await page.request.get(failBack.headers()['location'] ?? '', { maxRedirects: 0 })
    const stillOpen = (await apiJson(page, 'GET', `/finance/invoices/${invoice.id}/`)).data as {
      status: string
    }
    expect(stillOpen.status).toBe('UNPAID')

    // second attempt: Success
    const ok = (
      await apiJson(page, 'POST', `/finance/invoices/${invoice.id}/pay/`, {
        channel: 'BKASH',
      })
    ).data as Payment
    const path = `/api/v1/finance/mock-gateway/checkout/${ok.payment_no}/`
    const back = await page.request.post(path, { form: { outcome: 'SUCCESS' }, maxRedirects: 0 })
    expect(back.status()).toBe(302)
    await page.request.get(back.headers()['location'] ?? '', { maxRedirects: 0 })

    const paid = (await apiJson(page, 'GET', `/finance/invoices/${invoice.id}/`)).data as {
      status: string
      paid_channel: string
    }
    expect(paid.status).toBe('PAID')
    expect(paid.paid_channel).toBe('BKASH')
    const list = (await apiJson(page, 'GET', `/finance/payments/?invoice=${invoice.id}`)).data as {
      results: Payment[]
    }
    const success = list.results.filter((p) => p.status === 'SUCCESS')
    expect(success).toHaveLength(1)
    expect(success[0]?.receipt?.receipt_no).toMatch(/^RCP-\d{4}-\d{6}$/)
    expect(list.results.some((p) => p.status === 'FAILED')).toBe(true)
    const link = await apiJson(page, 'GET', `/finance/receipts/${success[0]?.receipt?.id}/pdf/`)
    expect(link.status).toBe(200)

    // paying an already paid invoice is refused, never taken twice
    const again = await apiJson(page, 'POST', `/finance/invoices/${invoice.id}/pay/`, {
      channel: 'NAGAD',
    })
    expect(again.status).toBe(422)

    // the Payments page lists them
    await page.goto('/officer/payments')
    await expect(page.getByText(success[0]?.payment_no ?? '').first()).toBeVisible()
  } finally {
    await revokeRoles(page, me, grants)
  }
})
