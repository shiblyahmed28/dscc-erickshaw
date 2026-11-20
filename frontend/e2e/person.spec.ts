import { randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'

// Person registry journey (P2.1). The e2e officer has role `admin`, which cannot create persons, so
// the test temporarily gives it the `officer` role (person.create/edit/view_full_nid) and ends that
// assignment at the end. Persons are history and are never deleted: each run adds one synthetic
// person whose NID starts with 999 (obviously fake) and is unique per run.

const BN_DIGITS = '০১২৩৪৫৬৭৮৯'
const toBn = (s: string) => s.replace(/\d/g, (d) => BN_DIGITS[Number(d)] ?? d)

test('create with a Bangla NID, find it, duplicate offers the existing record, reveal is audited', async ({
  page,
}) => {
  test.setTimeout(180_000)
  const nid = `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')
  const last4 = nid.slice(-4)
  const urls: string[] = []
  page.on('request', (r) => urls.push(r.url()))

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const roles = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const list = Array.isArray(roles) ? roles : roles.results
  const officer = list.find((r) => r.code === 'officer')
  expect(officer, 'the seeded officer role').toBeTruthy()
  const grant = await apiJson(page, 'POST', `/iam/users/${me.id}/roles/`, {
    role_id: officer?.id,
    scope_type: 'ALL',
    scope_ids: [],
    valid_from: null,
    valid_to: null,
  })
  expect(grant.status).toBe(201)
  const assignmentId = (grant.data as { id: string }).id

  try {
    await page.goto('/officer/persons/new')
    // 1) the NID in Bangla digits is normalised; unknown NID opens the form
    await page.getByLabel('এনআইডি নম্বর').fill(toBn(nid))
    await expect(page.getByLabel('এনআইডি নম্বর')).toHaveValue(nid)
    await page.getByRole('button', { name: 'এনআইডি যাচাই করুন' }).click()
    await expect(page.getByText('এই এনআইডির কোনো রেকর্ড নেই')).toBeVisible()
    await page.getByLabel('নাম (বাংলা)').fill('পরীক্ষামূলক চালক')
    await page.getByLabel('নাম (ইংরেজি, বড় হাতের অক্ষর)').fill('E2E TEST DRIVER')
    await page.getByLabel('জন্ম তারিখ').fill('1990-05-01')
    await page.getByLabel('লিঙ্গ').selectOption('MALE')
    await page.getByLabel('মোবাইল নম্বর').fill('01712344521')
    await page.getByLabel('ইনি একজন চালক').check()
    await page.getByRole('button', { name: 'ব্যক্তি সংরক্ষণ করুন' }).click()
    await expect(page).toHaveURL(/\/officer\/persons\/[0-9a-f-]{36}$/)
    const personUrl = page.url()
    const personId = personUrl.split('/').pop() ?? ''

    // 2) masked everywhere, driver number assigned at once
    const card = page.getByRole('region', { name: 'পরীক্ষামূলক চালক' })
    await expect(card.getByTestId('nid-value')).toHaveText(`•••••• ${toBn(last4)}`)
    await expect(card.getByText(/চালক DSCC-DRV-২০২৬-\d{6}|চালক DSCC-DRV-[০-৯-]+/)).toBeVisible()

    // 3) it shows in the drivers list and search finds it by name and by last four digits
    await page.goto('/officer/drivers')
    await page.getByLabel(/নাম, মালিক নং/).fill('পরীক্ষামূলক')
    await page.getByRole('button', { name: 'খুঁজুন' }).click()
    await expect(page.getByRole('link', { name: 'পরীক্ষামূলক চালক' }).first()).toBeVisible()
    const byLast4 = await apiJson(page, 'GET', `/person/persons/?q=${last4}`)
    expect((byLast4.data as { results: Array<{ id: string }> }).results.map((r) => r.id)).toContain(
      personId,
    )

    // 4) the same NID again: "open existing", no second record, and the NID is not in any URL
    await page.goto('/officer/persons/new')
    await page.getByLabel('এনআইডি নম্বর').fill(nid)
    await page.getByRole('button', { name: 'এনআইডি যাচাই করুন' }).click()
    await expect(page.getByText('এই এনআইডি আগেই নিবন্ধিত')).toBeVisible()
    await page.getByRole('link', { name: 'বিদ্যমান রেকর্ড খুলুন' }).click()
    await expect(page).toHaveURL(personUrl)
    expect(urls.some((u) => u.includes(nid))).toBe(false)

    // 5) reveal: a short reason is refused, a real one shows the NID for a moment and is audited
    await page.getByRole('button', { name: /দেখুন/ }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel(/কারণ/).fill('short')
    await dialog.getByRole('button', { name: 'এনআইডি দেখান' }).click()
    await expect(dialog.getByRole('alert')).toContainText('১০ অক্ষর')
    await dialog.getByLabel(/কারণ/).fill('E2E: checking the NID copy')
    await dialog.getByRole('button', { name: 'এনআইডি দেখান' }).click()
    await expect(page.getByTestId('nid-value')).toHaveText(toBn(nid))
    await page.getByRole('button', { name: /লুকান/ }).click()
    await expect(page.getByTestId('nid-value')).toHaveText(`•••••• ${toBn(last4)}`)
    const audit = (
      await apiJson(
        page,
        'GET',
        `/core/audit-logs/?entity=person.person&entity_id=${personId}&action=VIEW_SENSITIVE`,
      )
    ).data as { results: Array<{ after: { reason?: string } | null }> }
    expect(audit.results.length).toBeGreaterThanOrEqual(1)
    expect(JSON.stringify(audit)).not.toContain(nid)

    // 6) manual verification needs a verified NID copy: the server refuses without one
    const verify = await apiJson(page, 'POST', `/person/persons/${personId}/verify-nid/`)
    expect(verify.status).toBe(403) // the officer role has no person.verify_nid
  } finally {
    await apiJson(page, 'DELETE', `/iam/users/${me.id}/roles/${assignmentId}/`)
  }

  // the temporary role is gone again: the owners page is still allowed, creating is not
  await page.goto('/officer/persons/new')
  await expect(page.getByText('অনুমতি নেই')).toBeVisible()
})
