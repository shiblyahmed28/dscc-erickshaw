import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { submitCounterApplication } from './workflow-helpers'

// X8.1 (the X9.1 brief §5 table, the "reports" and "finance" rows): the pre-built reports open,
// their filters narrow them, the export is a real file, and the money a report shows is the money
// the counter took.

type Run = {
  rows: Record<string, unknown>[]
  totals: Record<string, string | number>
  filters: Record<string, unknown>
  value_labels: Record<string, [string, string]>
}

const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date())

test('the reports open, the filters narrow them, an export is a file and the money matches', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })

  // ---- the catalogue: the thirteen pre-built reports, each with a Bangla and an English title
  const catalogue = (await apiJson(page, 'GET', '/reports/fixed/reports/')).data as {
    reports: { key: string; title_bn: string; title_en: string }[]
  }
  const list = catalogue.reports
  expect(list.length, 'the pre-built reports').toBeGreaterThanOrEqual(13)
  for (const report of list) {
    expect(report.title_bn, `${report.key} has a Bangla title`).toBeTruthy()
    expect(report.title_en, `${report.key} has an English title`).toBeTruthy()
  }

  // ---- the officer's screen: the report page opens and carries the report's title
  const revenue = list.find((r) => r.key === 'revenue-summary')
  expect(revenue, 'the revenue summary is in the catalogue').toBeTruthy()
  await page.goto('/officer/reports/fixed/revenue-summary')
  await expect(
    page.getByText(new RegExp(`${revenue?.title_en}|${revenue?.title_bn}`)).first(),
  ).toBeVisible({ timeout: 30_000 })

  // ---- the money: the revenue summary of today, before and after the counter takes a payment
  const summary = async (query = '') =>
    (await apiJson(page, 'GET', `/reports/fixed/reports/revenue-summary/?period=today${query}`))
      .data as Run
  // the form is bought in cash when the counter starts the application, so the baseline is taken
  // after that and the difference below is the one invoice
  const app = await submitCounterApplication(page, tag)
  let invoiceId = ''
  await expect
    .poll(
      async () => {
        const tracker = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/tracker/`))
          .data as { steps: Array<{ status: string; invoice_id?: string }> }
        invoiceId = tracker.steps.find((s) => s.status === 'ACTIVE')?.invoice_id ?? ''
        return invoiceId
      },
      { timeout: 30_000, intervals: [1000] },
    )
    .not.toBe('')
  const invoice = (await apiJson(page, 'GET', `/finance/invoices/${invoiceId}/`)).data as {
    total: string
  }
  const before = await summary()
  const paid = await apiJson(page, 'POST', `/finance/invoices/${invoiceId}/mock-pay/`)
  expect(paid.status, JSON.stringify(paid.data)).toBe(200)
  // the report shows the same money the invoice carried (money is a decimal string, never a float)
  await expect
    .poll(
      async () => (Number((await summary()).totals.net) - Number(before.totals.net)).toFixed(2),
      { timeout: 30_000, intervals: [1000] },
    )
    .toBe(Number(invoice.total).toFixed(2))

  // ---- a filter narrows: a period with no payments is empty, and the echo names the period
  const longAgo = (
    await apiJson(
      page,
      'GET',
      '/reports/fixed/reports/revenue-summary/?period=custom&from=2001-01-01&to=2001-01-31',
    )
  ).data as Run
  expect(Number(longAgo.totals.net), 'no money in a month long gone').toBe(0)
  expect(longAgo.filters.from).toBe('2001-01-01')
  expect(longAgo.filters.to).toBe('2001-01-31')

  // ---- the export: queued, ready, a file that downloads and that holds the report
  const queued = await apiJson(page, 'POST', '/reports/fixed/reports/revenue-summary/export/', {
    format: 'CSV',
    filters: { period: 'custom', from: today, to: today },
  })
  expect(queued.status, JSON.stringify(queued.data)).toBe(201)
  const exportId = (queued.data as { id: string }).id
  await expect
    .poll(
      async () =>
        ((await apiJson(page, 'GET', `/reports/exports/${exportId}/`)).data as { status: string })
          .status,
      { timeout: 90_000, intervals: [1000] },
    )
    .toBe('READY')
  const link = (await apiJson(page, 'GET', `/reports/exports/${exportId}/download/`)).data as {
    download_url: string
  }
  expect(link.download_url, 'the export has a download link').toBeTruthy()
  // the file is fetched from the object store the way the browser would (the link is presigned)
  const file = await page.evaluate(async (url) => {
    const res = await fetch(url)
    return { ok: res.ok, text: await res.text() }
  }, link.download_url)
  expect(file.ok, 'the export file downloads').toBe(true)
  expect(file.text.length, 'the export file is not empty').toBeGreaterThan(20)
  // the CSV is the report: every fee-code row of the report is in it with the same net money,
  // named as the fee table names it (B-054: an export holds words, not codes)
  const after = await summary()
  const feeRows = after.rows.filter((r) => r.breakdown === 'fee_code')
  expect(feeRows.length, 'the day has fee rows').toBeGreaterThan(0)
  for (const row of feeRows) {
    const name = after.value_labels[String(row.key)]?.[0]
    expect(name, `${String(row.key)} has a name`).toBeTruthy()
    expect(file.text).toContain(`${name},,,${String(row.net)}`)
  }
})
