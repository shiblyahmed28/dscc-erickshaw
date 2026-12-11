import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from '../helpers'
import {
  approveGarage,
  fillInspection,
  grantRoles,
  payStageInvoice,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
  tickInspectionChecks,
} from '../workflow-helpers'

// X12.4: one application is processed end to end in the nothi style (`make e2e-style STYLE=nothi`):
// the four officer steps through the file view (folder tabs, the decision box with "sign and
// send"), to issuance. The same flow as approvals.spec.ts, which stays the test of classic.

test.skip(process.env.E2E_STYLE !== 'nothi', 'runs only with E2E_STYLE=nothi')

test('an application is processed to issuance in the nothi file view', async ({ page }) => {
  test.setTimeout(480_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/?ui=nothi')
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'nothi')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'officer',
    'police_inspector',
    'police_countersigner',
    'cro',
  ])

  try {
    const app = await submitCounterApplication(page, tag)
    await reachInspection(page, app)

    const openFromInbox = async (role: string) => {
      let task = ''
      await expect
        .poll(
          async () => {
            const rows = (
              (
                await apiJson(
                  page,
                  'GET',
                  `/workflow/approval-tasks/?view=unclaimed&q=${app.no}&page_size=50`,
                )
              ).data as { results: Array<{ id: string; step: { role_code: string } }> }
            ).results
            task = rows.find((r) => r.step.role_code === role)?.id ?? ''
            return task
          },
          { timeout: 60_000, intervals: [1000], message: `an open ${role} task for ${app.no}` },
        )
        .not.toBe('')
      await page.goto(`/officer/approvals/${task}`)
      // the file view: its number as the title, the round stamp of the step, the decision box
      await expect(page.getByRole('heading', { name: app.no, level: 2 })).toBeVisible({
        timeout: 30_000,
      })
      await expect(page.locator('[data-slot="file-stamp"]')).toBeVisible()
      await expect(page.getByRole('region', { name: 'সিদ্ধান্ত' })).toBeVisible()
    }
    const tab = (name: string) => page.getByRole('tab', { name, exact: true })
    const cancelDecision = () =>
      page
        .getByRole('region', { name: 'সিদ্ধান্ত' })
        .getByRole('button', { name: 'বাতিল', exact: true })
        .click()
    const signAndSend = () =>
      page.getByRole('button', { name: 'স্বাক্ষর করে পাঠান', exact: true }).click()
    const approve = async () => {
      await signAndSend()
      await page.getByLabel('মন্তব্য (ঐচ্ছিক)').fill('পরীক্ষা অনুমোদন')
      await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
      await expect(page.getByText('অনুমোদিত', { exact: true }).first()).toBeVisible({
        timeout: 15_000,
      })
    }

    // 1) inspector: the step opens on its inspection tab; sending is blocked until one passes
    await openFromInbox('police_inspector')
    await expect(tab('পরিদর্শন')).toHaveAttribute('aria-selected', 'true')
    await signAndSend()
    await expect(
      page.getByRole('alert').filter({ hasText: 'কোনো উত্তীর্ণ ফিটনেস পরিদর্শন' }),
    ).toBeVisible()
    await cancelDecision()
    await page.getByRole('button', { name: 'পরিদর্শন শুরু করুন' }).click()
    await fillInspection(page, { horn: '38', speed: '24' })
    await tickInspectionChecks(page)
    await page.getByRole('button', { name: 'পরিদর্শন সম্পন্ন করুন' }).click()
    await expect(page.getByRole('button', { name: 'সনদের পিডিএফ' })).toBeVisible({
      timeout: 20_000,
    })
    await openFromInbox('police_inspector')
    await approve()

    // 2) Traffic: the certificate is countersigned (which also approves the task)
    await openFromInbox('police_countersigner')
    await signAndSend()
    await expect(page.getByRole('alert').filter({ hasText: 'প্রতিস্বাক্ষর করেনি' })).toBeVisible()
    await cancelDecision()
    await page.getByRole('button', { name: 'প্রতিস্বাক্ষর ও অনুমোদন করুন' }).click()
    await expect(page.getByText('প্রতিস্বাক্ষর ও অনুমোদন সম্পন্ন').first()).toBeVisible({
      timeout: 20_000,
    })
    await payStageInvoice(page, app)

    // 3) DSCC verification: the documents tab, every document verified, then sign and send
    await openFromInbox('officer')
    await signAndSend()
    await expect(page.getByRole('alert').filter({ hasText: 'নথি যাচাই' })).toBeVisible()
    await cancelDecision()
    await tab('নথিপত্র').click()
    const verify = page.getByRole('button', { name: 'যাচাই করুন', exact: true })
    await expect(verify.first()).toBeVisible({ timeout: 15_000 })
    const total = await verify.count()
    expect(total).toBeGreaterThanOrEqual(4)
    for (let i = 0; i < total; i++) await verify.nth(i).click()
    await expect(page.getByText('যাচাইকৃত', { exact: true })).toHaveCount(total, { timeout: 20_000 })
    await approve()

    // 4) CRO: the final decision
    await approveGarage(page, app.id)
    await openFromInbox('cro')
    await approve()

    await expect
      .poll(
        async () =>
          (
            (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
              state: string
            }
          ).state,
        { timeout: 90_000, intervals: [1000] },
      )
      .toBe('READY_FOR_COLLECTION')

    // the application's own file view shows the number, the stamp and the note sheet
    await page.goto(`/officer/applications/${app.id}`)
    await expect(page.getByRole('heading', { name: app.no, level: 2 })).toBeVisible({
      timeout: 30_000,
    })
    await expect(page.getByRole('region', { name: 'নোটশিট' })).toBeVisible()
  } finally {
    await revokeRoles(page, me, grants)
  }
})
