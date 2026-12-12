import { createHash, createHmac, randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson } from './helpers'

// X13.5: a UHF reader end to end in the browser. The administrator registers a reader on the Tags
// page and is shown its credential once; a "reader" (this spec, signing with that credential like a
// device would) posts a read of a tag the registry does not know; the police watch list shows it;
// a person dismisses it with a reason. A replayed request, a wrong credential and a stale clock are
// refused. The simulator's chips and plates are covered by the backend tests; no real reader is used.

const READERS_TAB = 'ইউএইচএফ রিডার'
const REGISTER = 'নিবন্ধন'
const COPIED = 'আমি কপি করেছি'
const DISMISS = 'বাদ দিন'

function sign(secret: string, reader: string, timestamp: number, body: string) {
  const bodyHash = createHash('sha256').update(body).digest('hex')
  return createHmac('sha256', secret).update(`${reader}.${timestamp}.${bodyHash}`).digest('hex')
}

async function post(
  page: Page,
  reader: string,
  secret: string,
  body: string,
  timestamp = Math.floor(Date.now() / 1000),
) {
  return page.request.post('/api/v1/tags/reads/', {
    data: body,
    headers: {
      'content-type': 'application/json',
      'x-reader-id': reader,
      'x-reader-timestamp': String(timestamp),
      'x-reader-signature': sign(secret, reader, timestamp, body),
    },
  })
}

test('a reader is registered, sends a read, and the police dismiss what it flagged', async ({
  page,
}) => {
  test.setTimeout(180_000)
  await page.goto('/officer/tags')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })

  // ---- 1) register a reader: the credential is shown once
  const code = `e2e-${randomBytes(3).toString('hex')}`
  await page.getByRole('tab', { name: READERS_TAB }).click()
  await page.getByLabel('রিডারের কোড').fill(code)
  await page.getByLabel('নাম', { exact: true }).fill('E2E reader')
  await page
    .getByRole('form', { name: 'রিডার নিবন্ধন করুন' })
    .getByRole('button', { name: REGISTER })
    .click()
  const box = page.getByTestId('reader-credential')
  await expect(box).toBeVisible()
  const secret = (await box.locator('code').innerText()).trim()
  expect(secret.length).toBeGreaterThan(30)
  await page.getByRole('button', { name: COPIED }).click()
  await expect(page.getByTestId('reader-credential')).toHaveCount(0)
  await expect(page.getByText(secret)).toHaveCount(0) // it is gone from the page
  await expect(page.getByRole('cell', { name: code })).toBeVisible()

  // ---- 2) the reader posts a read of a tag nobody registered (an EPC of ours, no proof)
  const tid = `E2${randomBytes(11).toString('hex').toUpperCase()}`
  const epc = `3034${randomBytes(10).toString('hex').toUpperCase()}`
  const body = JSON.stringify({ reads: [{ tid, epc, time: new Date().toISOString() }] })
  const stamp = Math.floor(Date.now() / 1000)
  const accepted = await post(page, code, secret, body, stamp)
  expect(accepted.status()).toBe(202)
  expect(Object.keys(await accepted.json()).sort()).toEqual(
    ['duplicates', 'hits', 'received', 'stored'].sort(),
  )
  // the same signed request again is a replay; a wrong key and a stale clock are refused
  expect((await post(page, code, secret, body, stamp)).status()).toBe(409)
  const wrong = await post(page, code, 'not-the-credential', body)
  expect(wrong.status()).toBe(401)
  expect((await wrong.json()).code).toBe('READER_AUTH_FAILED')
  const stale = await post(page, code, secret, body, Math.floor(Date.now() / 1000) - 600)
  expect(stale.status()).toBe(401)
  expect((await stale.json()).code).toBe('READER_TIMESTAMP_OLD')

  // ---- 3) the watch list shows it, not proven; a person dismisses it with a reason
  const listed = await apiJson(page, 'GET', `/tags/watch/?q=${tid}`)
  expect(listed.status).toBe(200)
  await page.goto('/officer/watch')
  await page.getByLabel('নম্বর বা ট্যাগ দিয়ে খুঁজুন').fill(tid)
  const row = page.getByRole('row').filter({ hasText: tid })
  await expect(row).toBeVisible()
  await expect(row).toContainText('প্রমাণহীন')
  await row.getByRole('button', { name: DISMISS }).click()
  const form = page.getByRole('form', { name: DISMISS })
  await form.getByLabel('বাদ দেওয়ার কারণ').fill('a tag from a shop, not ours')
  await form.getByRole('button', { name: DISMISS }).click()
  await expect(page.getByRole('row').filter({ hasText: tid })).toHaveCount(0) // closed: off "open"

  // ---- 4) the reader's own page of the reports shows what it did
  const report = await apiJson(page, 'GET', '/reports/fixed/reports/tag-readers/?period=today')
  expect(report.status).toBe(200)
  const rows = (report.data as { rows: { reader_code: string; reads: number }[] }).rows
  expect(rows.find((r) => r.reader_code === code)?.reads).toBe(1)

  // ---- 5) disable the reader: it is refused from then on
  await page.goto('/officer/tags')
  await page.getByRole('tab', { name: READERS_TAB }).click()
  const mine = page.getByRole('row').filter({ hasText: code })
  await mine.getByRole('button', { name: 'বন্ধ করুন' }).click()
  await expect(mine).toContainText('বন্ধ')
  const later = JSON.stringify({ reads: [{ tid, epc, time: new Date().toISOString() }] })
  expect((await post(page, code, secret, later)).status()).toBe(401)
})
