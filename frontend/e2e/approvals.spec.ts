import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import {
  fillInspection,
  grantRoles,
  revokeRoles,
  submitCounterApplication,
} from './workflow-helpers'

// E5 (P3.2, extended in P3.3): a counter application is submitted through the API, then walked
// through the four default steps (reviewer → inspector → traffic countersigner → approver) in the
// real inbox and review screens. The Inspector step needs a passing inspection (done in the form)
// and the Traffic step countersigns the certificate. The e2e officer has role `admin` (no approval
// rights), so the test temporarily grants it the roles it needs and ends those assignments at the
// end. Persons, vehicles and garages are history and stay: each run adds synthetic rows.

test('a counter application goes through the four approval steps in the inbox to APPROVED', async ({
  page,
}) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'operator',
    'reviewer',
    'inspector',
    'traffic_countersigner',
    'approver',
  ])

  try {
    const app = await submitCounterApplication(page, tag)

    const openFromInbox = async () => {
      await page.goto('/officer/approvals')
      await page.getByRole('tab', { name: /দাবিহীন/ }).click()
      const list = page.getByRole('list', { name: 'দাবিহীন' })
      await list.getByRole('link', { name: app.no }).click()
      await expect(page).toHaveURL(/\/officer\/approvals\/[0-9a-f-]{36}$/)
    }
    const approve = async () => {
      await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
      await page.getByLabel('মন্তব্য (ঐচ্ছিক)').fill('পরীক্ষা অনুমোদন')
      await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
      await expect(page.getByText('অনুমোদিত', { exact: true }).first()).toBeVisible({
        timeout: 15_000,
      })
    }

    // 1) reviewer: the gate blocks approval until every document is verified
    await openFromInbox()
    await expect(page.getByRole('heading', { name: app.no, level: 2 })).toBeVisible()
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'নথি যাচাই' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'নিশ্চিত করুন' })).toBeDisabled()
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
    const verify = page.getByRole('button', { name: 'যাচাই করুন', exact: true })
    await expect(verify.first()).toBeVisible({ timeout: 15_000 }) // the application has loaded
    const total = await verify.count()
    expect(total).toBeGreaterThanOrEqual(4) // NID copy, two photos, signed form
    for (let i = 0; i < total; i++) await verify.nth(i).click()
    await expect(page.getByText('যাচাইকৃত', { exact: true })).toHaveCount(total, { timeout: 20_000 })
    await expect(page.getByRole('alert').filter({ hasText: 'অনুমোদনের আগে প্রয়োজন' })).toHaveCount(
      0,
      {
        timeout: 15_000,
      },
    )
    await approve()

    // 2) inspector: approval is blocked until a PASS inspection exists, then the form is filled
    await openFromInbox()
    await expect(page.getByRole('region', { name: 'অনুমোদনের ধাপ' })).toContainText('2.')
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(
      page.getByRole('alert').filter({ hasText: 'কোনো উত্তীর্ণ ফিটনেস পরিদর্শন' }),
    ).toBeVisible()
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
    await page.getByRole('button', { name: 'পরিদর্শন শুরু করুন' }).click()
    await fillInspection(page, { horn: '38', speed: '24' })
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await openFromInbox()
    await approve()

    // 3) traffic: the certificate must be countersigned (which also approves the task)
    await openFromInbox()
    await expect(page.getByRole('region', { name: 'অনুমোদনের ধাপ' })).toContainText('3.')
    await page.getByRole('button', { name: 'অনুমোদন', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'প্রতিস্বাক্ষর করেনি' })).toBeVisible()
    await page
      .getByRole('region', { name: 'সিদ্ধান্ত' })
      .getByRole('button', { name: 'বাতিল', exact: true })
      .click()
    await page.getByRole('button', { name: 'প্রতিস্বাক্ষর ও অনুমোদন করুন' }).click()
    await expect(page.getByText('প্রতিস্বাক্ষর ও অনুমোদন সম্পন্ন').first()).toBeVisible({
      timeout: 20_000,
    })

    // 4) approver: the final step needs the documents verified and the fee paid (both hold)
    await openFromInbox()
    await approve()

    // the application ends APPROVED, with the events logged
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      state: string
    }
    expect(detail.state).toBe('APPROVED')
    const flow = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/workflow/`))
      .data as {
      steps: Array<{ status: string }>
    }
    expect(flow.steps.map((s) => s.status)).toEqual(['DONE', 'DONE', 'DONE', 'DONE'])
    const timeline = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/timeline/`))
      .data as Array<{
      event: string
    }>
    expect(timeline.filter((e) => e.event === 'STEP_APPROVED')).toHaveLength(4)
    expect(timeline.map((e) => e.event)).toContain('APPROVED')
    await page.goto(`/officer/applications/${app.id}`)
    await expect(page.getByText('অনুমোদিত').first()).toBeVisible()
  } finally {
    await revokeRoles(page, me, grants)
  }
})
