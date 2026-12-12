import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson, CITIZEN_URL } from './helpers'
import { grantRoles, revokeRoles, submitCounterApplication } from './workflow-helpers'

// X9.1 H.4 (3) (ADR-X73): the receipt's QR opens a page the citizen portal **actually serves**.
//
// The bug: the receipt PDF's QR was built from `PUBLIC_BASE_URL` + `/receipt/<token>`, but the
// citizen SPA is mounted under `/citizen` (frontend/src/apps/citizen/main.tsx) and nginx proxies
// only `^~ /citizen(/|$)` to it — so every receipt PDF carried a link that answered 404.
//
// The spec walks the real path: an invoice is paid, the receipt is issued, its own link hands out
// the public page (the URL the QR encodes), and the page is opened **with no login at all**
// (ADR-X12: the page never asks for a login) in a fresh browser context.

type Row = Record<string, unknown> & { id: string }

async function call<T = Row>(page: Page, method: string, path: string, body?: unknown): Promise<T> {
  const res = await apiJson(page, method, path, body)
  expect(res.status, `${method} ${path}: ${JSON.stringify(res.data)}`).toBeLessThan(300)
  return res.data as T
}

test('the receipt QR opens a public page that needs no login', async ({ page, browser }) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator', 'finance_officer'])
  const stranger = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    // ---- a paid invoice, so a receipt exists
    const app = await submitCounterApplication(page, tag)
    const detail = await call<{ applicant_person_id: string }>(
      page,
      'GET',
      `/workflow/applications/${app.id}/`,
    )
    const invoice = await call<{ id: string }>(page, 'POST', '/finance/invoices/', {
      payer_person_id: detail.applicant_person_id,
      lines: [{ code: 'FITNESS', quantity: 1 }],
    })
    const paid = await call<{ id: string }>(
      page,
      'POST',
      `/finance/invoices/${invoice.id}/mock-pay/`,
    )
    expect(paid.id, 'the mock payment exists').toBeTruthy()

    // ---- the receipt: its own link hands out the public page its QR points at
    const payments = (await apiJson(page, 'GET', `/finance/payments/?invoice=${invoice.id}`))
      .data as { results: { id: string; status: string; receipt: { id: string } | null }[] }
    const success = payments.results.find((p) => p.status === 'SUCCESS')
    expect(success?.receipt?.id, 'the receipt exists').toBeTruthy()

    const link = await call<{ url: string; receipt_no: string; verify_url: string }>(
      page,
      'GET',
      `/finance/receipts/${success?.receipt?.id}/pdf/`,
    )
    expect(link.receipt_no, 'the receipt has a number').toMatch(/^RCP-\d{4}-\d{6}$/)

    // the URL the QR encodes: the citizen portal's public receipt page, not the bare root
    expect(link.verify_url, 'the public page is on the citizen portal').toContain(
      '/citizen/receipt/',
    )
    expect(link.verify_url, 'the public page is on the citizen origin').toContain(
      new URL(CITIZEN_URL).host,
    )

    // ---- the page opens with no login at all (ADR-X12), in a browser that has never signed in
    const anon = await stranger.newPage()
    await anon.goto(link.verify_url)
    await expect(anon.getByRole('heading', { name: /পেমেন্ট রসিদ|Payment receipt/ })).toBeVisible({
      timeout: 30_000,
    })
    // the summary: the receipt number, the amount, the invoice number and the state
    await expect(anon.getByText(link.receipt_no)).toBeVisible()
    await expect(anon.getByText(link.receipt_no).first()).toBeVisible()
    const body = await anon.locator('body').innerText()
    expect(body, 'the invoice number is on the page').toMatch(/INV-/)
    expect(body, 'the state is on the page').toMatch(/বৈধ|Valid/)
    // no login was asked for: the page is the receipt, not a sign-in form. The header shows
    // "সাইন ইন করা নেই" ("not signed in") as a **status**, which is not a request to sign in —
    // so the proof is that there is no password field and no sign-in button.
    expect(anon.url(), 'the page stayed on the receipt').toContain('/citizen/receipt/')
    await expect(anon.locator('input[type=password]'), 'no password field').toHaveCount(0)
    await expect(
      anon.getByRole('button', { name: /লগইন|Sign in|সাইন ইন/ }),
      'no sign-in button',
    ).toHaveCount(0)
  } finally {
    await stranger.close()
    await revokeRoles(page, me, grants)
  }
})
