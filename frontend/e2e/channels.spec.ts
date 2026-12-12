import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles, submitCounterApplication } from './workflow-helpers'

// W3.1: every button of the payment page pays an invoice through the labelled mock checkout, and the
// channel list the page shows is the master. Written against the API like payments.spec.ts; not
// run when it was written (the e2e run was declined), run `make e2e`.

const CHANNELS = [
  'BKASH',
  'EKPAY',
  'JANATA',
  'DHAKA_BANK',
  'BRAC',
  'MTB',
  'COMMUNITY',
  'SHIMANTO',
  'DBBL_NEXUS',
]

test('each online channel pays an invoice; the buttons are the channel master', async ({
  page,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator', 'finance_officer'])
  try {
    const app = await submitCounterApplication(page, tag)
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      applicant_person_id: string
    }
    const list = (await apiJson(page, 'GET', '/finance/channels/')).data as {
      channels: Array<{ code: string; mode: string }>
    }
    expect(list.channels.map((c) => c.code)).toEqual([...CHANNELS, 'COUNTER', 'PAY_ORDER'])
    for (const channel of CHANNELS) {
      const made = await apiJson(page, 'POST', '/finance/invoices/', {
        payer_person_id: detail.applicant_person_id,
        lines: [{ code: 'PLATE_PRINT', quantity: 1 }],
      })
      expect(made.status).toBe(201)
      const invoice = made.data as { id: string; payee: { code: string } }
      expect(invoice.payee.code).toBe('DSCC')
      const pay = await apiJson(page, 'POST', `/finance/invoices/${invoice.id}/pay/`, { channel })
      expect([200, 201], `${channel}: ${JSON.stringify(pay.data)}`).toContain(pay.status)
      const started = pay.data as { payment_no: string }
      const path = `/api/v1/finance/mock-gateway/checkout/${started.payment_no}/`
      expect((await page.request.get(path)).status()).toBe(200)
      const back = await page.request.post(path, { form: { outcome: 'SUCCESS' }, maxRedirects: 0 })
      expect(back.status()).toBe(302)
      await page.request.get(back.headers()['location'] ?? '', { maxRedirects: 0 })
      const paid = (await apiJson(page, 'GET', `/finance/invoices/${invoice.id}/`)).data as {
        status: string
        paid_channel: string
      }
      expect([paid.status, paid.paid_channel]).toEqual(['PAID', channel])
    }
  } finally {
    await revokeRoles(page, me, grants)
  }
})
