import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'

// Settings journey (P1.4): a future fee change, a future rule change, a holiday, locked past dates.
// Only future-dated changes are made and all of them are removed at the end, so today's values in
// the dev database never change. Runs as the e2e officer (role `admin`).

const dhaka = (offsetDays = 0) => {
  const d = new Date(Date.now() + offsetDays * 86_400_000)
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(d)
}

type Version = { id: string; status: string; amount?: string; value?: unknown }

test('fee and rule changes from a future date, a holiday, and locked past dates', async ({
  page,
}) => {
  test.setTimeout(180_000)
  const future = dhaka(30)
  await page.goto('/officer/settings')
  await expect(page.getByRole('heading', { name: 'সেটিংস ও নিয়ম' }).first()).toBeVisible({
    timeout: 30_000,
  })
  await expect(page.getByRole('region', { name: 'প্রতি এনআইডিতে নিবন্ধন' })).toBeVisible()

  let holiday = ''
  try {
    // 1) fees: change REG_2P from next month; today's price stays, the history shows both
    await page.goto('/officer/settings/fees')
    await page
      .getByText(/নিবন্ধন ফি \(দুই যাত্রী\)/)
      .first()
      .click()
    const sheet = page.getByRole('dialog')
    await sheet.getByRole('button', { name: 'তারিখ থেকে পরিমাণ বদলান…' }).click()
    const change = page.getByRole('dialog').last()
    await change.getByLabel('পরিমাণ (৳)').fill('9000')
    await change.getByLabel('কার্যকর হবে').fill(future)
    await change.getByLabel('গেজেট / অনুমোদনের সূত্র').fill('E2E notice 1')
    await change.getByLabel('কারণ').fill('E2E future price')
    await change.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }).click()
    const plan = change.getByRole('region', { name: 'কী বদলাবে' })
    await expect(plan).toContainText('নতুন সংস্করণ')
    await expect(plan).toContainText('খোলা সময়সীমা সরবে: নেই')
    await change.getByRole('button', { name: 'নিশ্চিত করে সংরক্ষণ' }).click()
    await expect(page.getByText('ফি সংরক্ষিত হয়েছে')).toBeVisible()

    const today = (await apiJson(page, 'GET', '/finance/fees/quote/?code=REG_2P')).data as {
      amount: string
    }
    const later = (await apiJson(page, 'GET', `/finance/fees/quote/?code=REG_2P&on=${future}`))
      .data as { amount: string }
    expect([today.amount, later.amount]).toEqual(['8000.00', '9000.00'])
    const history = (await apiJson(page, 'GET', '/finance/fee-types/REG_2P/versions/'))
      .data as Version[]
    expect(history.map((h) => h.status)).toEqual(['CURRENT', 'FUTURE'])
    await expect(page.getByRole('dialog').first().getByText('৳ ৯,০০০').first()).toBeVisible()

    // delete the scheduled version in the UI (a reason is required)
    await page.getByRole('dialog').first().getByRole('button', { name: 'মুছুন' }).click()
    const confirm = page.getByRole('dialog').last()
    await confirm.getByLabel('কারণ').fill('E2E cleanup')
    await confirm.getByRole('button', { name: 'মুছুন' }).click()
    await expect(page.getByText('নির্ধারিত সংস্করণ মুছে ফেলা হয়েছে')).toBeVisible()
    const after = (await apiJson(page, 'GET', `/finance/fees/quote/?code=REG_2P&on=${future}`))
      .data as { amount: string }
    expect(after.amount).toBe('8000.00')

    // 2) rules: schedule a new horn limit (an integer input generated from the rule's schema)
    await page.goto('/officer/settings/rules')
    await page.getByRole('cell', { name: 'HORN_MAX_DB' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'তারিখ থেকে পরিবর্তন…' }).click()
    const ruleDialog = page.getByRole('dialog').last()
    await ruleDialog.getByLabel('নতুন মান').fill('42')
    await ruleDialog.getByLabel('কার্যকর হবে').fill(future)
    await ruleDialog.getByLabel('গেজেট / অনুমোদনের সূত্র').fill('E2E notice 2')
    await ruleDialog.getByLabel('কারণ').fill('E2E future horn limit')
    await ruleDialog.getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }).click()
    await ruleDialog.getByRole('button', { name: 'নিশ্চিত করে সংরক্ষণ' }).click()
    await expect(page.getByText('নিয়ম সংরক্ষিত হয়েছে')).toBeVisible()
    const rules = (await apiJson(page, 'GET', '/core/rules/HORN_MAX_DB/history/')).data as Version[]
    expect(rules.map((r) => [r.status, r.value])).toEqual([
      ['CURRENT', 40],
      ['FUTURE', 42],
    ])

    // 3) calendar: a future working day becomes a holiday; past dates are locked
    holiday = dhaka(10)
    for (let i = 10; [0, 5, 6].includes(new Date(`${holiday}T00:00:00Z`).getUTCDay()); i++)
      holiday = dhaka(i + 1)
    await page.goto('/officer/settings/calendar')
    // yesterday is in its own year, which is not the holiday's year in the last days of December
    // (B-022: the spec looked for 21 December in the 2027 calendar)
    await page.getByLabel('সাল').selectOption(dhaka(-1).slice(0, 4))
    await expect(page.locator(`button[data-date="${dhaka(-1)}"]`)).toBeDisabled()
    await page.getByLabel('সাল').selectOption(holiday.slice(0, 4))
    await page.locator(`button[data-date="${holiday}"]`).click()
    const dayDialog = page.getByRole('dialog')
    await dayDialog.getByLabel('এটি কর্মদিবস').uncheck()
    await dayDialog.getByLabel('টীকা (ইংরেজি)').fill('E2E holiday')
    await dayDialog.getByLabel('কারণ').fill('E2E test holiday')
    await dayDialog.getByRole('button', { name: 'সংরক্ষণ' }).click()
    await expect(page.getByText('ক্যালেন্ডার সংরক্ষিত হয়েছে')).toBeVisible()
    await expect(page.locator(`button[data-date="${holiday}"]`)).toHaveAttribute(
      'data-state',
      'holiday',
    )
    const year = (await apiJson(page, 'GET', `/core/calendar/?year=${holiday.slice(0, 4)}`))
      .data as { exceptions: Array<{ date: string }> }
    expect(year.exceptions.map((e) => e.date)).toContain(holiday)
    const counted = (
      await apiJson(page, 'GET', `/core/calendar/working-days/?from=${dhaka(-1)}&n=0`)
    ).status
    expect(counted).toBe(200)

    // back to the normal week rule in the UI
    await page.locator(`button[data-date="${holiday}"]`).click()
    await page.getByRole('dialog').getByLabel('কারণ').fill('E2E cleanup')
    await page
      .getByRole('dialog')
      .getByRole('button', { name: 'সাধারণ সপ্তাহের নিয়মে ফিরুন' })
      .click()
    await expect(page.getByText('সাধারণ সপ্তাহের নিয়মে ফেরানো হয়েছে')).toBeVisible()
    holiday = ''

    // the audit log records the changes
    await page.goto('/officer/admin/audit')
    await page.getByLabel('বিষয় (যেমন core.file)').fill('finance.fee_type')
    await page.getByRole('button', { name: 'খুঁজুন' }).click()
    await expect(
      page.getByRole('table', { name: 'অডিট লগ' }).getByText('finance.fee_type').first(),
    ).toBeVisible()
  } finally {
    // remove everything this test scheduled
    const fees = (await apiJson(page, 'GET', '/finance/fee-types/REG_2P/versions/'))
      .data as Version[]
    for (const v of fees.filter((x) => x.status === 'FUTURE'))
      await apiJson(page, 'DELETE', `/finance/fee-types/versions/${v.id}/`, {
        reason: 'E2E cleanup',
      })
    const rules = (await apiJson(page, 'GET', '/core/rules/HORN_MAX_DB/history/')).data as Version[]
    for (const v of rules.filter((x) => x.status === 'FUTURE'))
      await apiJson(page, 'DELETE', `/core/rules/versions/${v.id}/`, { reason: 'E2E cleanup' })
    if (holiday)
      await apiJson(page, 'DELETE', `/core/calendar/${holiday}/`, { reason: 'E2E cleanup' })
  }
})
