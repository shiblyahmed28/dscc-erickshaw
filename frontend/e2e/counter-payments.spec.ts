import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson, openFolderTab } from './helpers'
import {
  grantRoles,
  reachInspection,
  reachRegistrationFee,
  revokeRoles,
  submitCounterApplication,
  waitForState,
} from './workflow-helpers'

// X2.3: a counter operator takes the payments of an application from its own screen (a panel of
// every invoice with its status, "Record payment", the receipt) and finds an invoice from the
// "Counter payment" page by application number or by mobile; a NID is only ever sent in a POST.

type InvoiceRow = { id: string; invoice_no: string; status: string; application_no: string | null }

test('counter payment: pay a stage from the application screen and find it again by search', async ({
  page,
}) => {
  test.setTimeout(180_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const app = await submitCounterApplication(page, tag)

  // 1) the application screen lists the invoices of every stage that exists (the fitness fee is
  // due after the submit) and the operator records the payment there
  await page.goto(`/officer/applications/${app.id}`)
  const panel = page.getByRole('list', { name: 'এই আবেদনের পরিশোধ' })
  await openFolderTab(page, 'পরিশোধ', panel)
  await expect(panel).toBeVisible({ timeout: 30_000 })
  const row = panel.getByRole('listitem').first()
  await expect(row).toContainText('অপরিশোধিত')
  await row.getByRole('button', { name: 'পরিশোধ নথিভুক্ত করুন' }).click()
  await page.getByRole('button', { name: 'নগদ নিন ও রসিদ দিন' }).click()
  await expect(page.getByText('পরিশোধিত। রসিদ দেওয়া হয়েছে।')).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('button', { name: /রসিদ ছাপুন RCP-/ })).toBeVisible()

  // 2) the invoice is PAID now and its receipt can be printed again from the panel
  await page.reload()
  const paidList = page.getByRole('list', { name: 'এই আবেদনের পরিশোধ' })
  await openFolderTab(page, 'পরিশোধ', paidList)
  const paid = paidList.getByRole('listitem').first()
  await expect(paid).toContainText('পরিশোধিত')
  await paid.getByRole('button', { name: 'রসিদ', exact: true }).click()
  await expect(paid.getByRole('button', { name: /রসিদ ছাপুন RCP-/ })).toBeVisible()

  // 3) the counter payment page finds the application's open invoices by its number
  const open = (
    (await apiJson(page, 'GET', `/finance/invoices/?application=${app.id}`)).data as {
      results: InvoiceRow[]
    }
  ).results.filter((i) => i.status !== 'PAID')
  if (open.length > 0) {
    await page.goto('/officer/payments/counter')
    await page.getByLabel('চালান নম্বর, আবেদন নম্বর, নাম, মোবাইল বা এনআইডি').fill(app.no)
    await expect(
      page.getByRole('button', { name: new RegExp(open[0]?.invoice_no ?? '') }),
    ).toBeVisible()
  }

  // 4) a NID is never in a URL: the search by NID goes out as a POST
  const urls: string[] = []
  page.on('request', (r) => urls.push(r.url()))
  await page.goto('/officer/payments/counter')
  await page.getByLabel('চালান নম্বর, আবেদন নম্বর, নাম, মোবাইল বা এনআইডি').fill('1234567890123')
  await page.getByRole('button', { name: 'এনআইডি দিয়ে খুঁজুন' }).click()
  await expect(page.getByText('কোনো খোলা চালান পাওয়া যায়নি।')).toBeVisible({ timeout: 15_000 })
  expect(urls.some((u) => u.includes('1234567890123'))).toBe(false)
})

/** Records the one unpaid invoice of the application as cash, from the application screen. */
async function payOnScreen(page: Page, applicationId: string) {
  await page.goto(`/officer/applications/${applicationId}`)
  const panel = page.getByRole('list', { name: 'এই আবেদনের পরিশোধ' })
  await openFolderTab(page, 'পরিশোধ', panel)
  const unpaid = panel.getByRole('listitem').filter({ hasText: 'অপরিশোধিত' })
  await expect(unpaid).toHaveCount(1, { timeout: 30_000 })
  await unpaid.getByRole('button', { name: 'পরিশোধ নথিভুক্ত করুন' }).click()
  await page.getByRole('button', { name: 'নগদ নিন ও রসিদ দিন' }).click()
  await expect(page.getByText('পরিশোধিত। রসিদ দেওয়া হয়েছে।')).toBeVisible({ timeout: 30_000 })
}

test('every stage fee of an application is paid from its own screen', async ({ page }) => {
  test.setTimeout(420_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['officer'])
  try {
    const app = await submitCounterApplication(page, tag)
    // the fitness fee
    await waitForState(page, app.id, 'FITNESS_FEE_DUE')
    await payOnScreen(page, app.id)
    // the booking and the inspection (reachInspection pays nothing: the fee is already paid)
    await reachInspection(page, app, { alreadyPaid: true })
    await reachRegistrationFee(page, app)
    // the registration fee
    await payOnScreen(page, app.id)
    await waitForState(page, app.id, 'UNDER_DSCC_VERIFICATION')
  } finally {
    await revokeRoles(page, me, grants)
  }
})
