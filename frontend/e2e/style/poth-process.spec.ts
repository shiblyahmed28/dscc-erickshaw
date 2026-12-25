import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from '../helpers'
import {
  grantRoles,
  reachFinalApproval,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
  waitForState,
} from '../workflow-helpers'

// X12.5: the Path officer screens (`make e2e-style STYLE=poth`): two applications waiting for the
// CRO are decided from the split inbox with the keyboard, then a register is filtered by facets.
// The same decisions as approvals.spec.ts (classic); only the screen differs.

test.skip(process.env.E2E_STYLE !== 'poth', 'runs only with E2E_STYLE=poth')

test('two applications are approved from the split inbox with the keyboard', async ({ page }) => {
  test.setTimeout(600_000)
  const tag = randomBytes(3).toString('hex')

  await page.goto('/officer/?ui=poth')
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'officer',
    'police_inspector',
    'police_countersigner',
    'cro',
  ])

  try {
    // both applications carry the tag in the owner's name, so one search finds the pair
    const apps = [
      await submitCounterApplication(page, `${tag}a`),
      await submitCounterApplication(page, `${tag}b`),
    ]
    for (const app of apps) {
      await reachInspection(page, app)
      await reachFinalApproval(page, app)
      await waitForState(page, app.id, 'AWAITING_FINAL_APPROVAL')
    }

    await page.goto(`/officer/approvals?view=all&q=${tag}`)
    const items = page.locator('[data-slot="inbox-list"] [role="option"]')
    await expect(items).toHaveCount(2, { timeout: 60_000 })
    // the first is open at once, the choice is in the address
    await expect(page.locator('[data-slot="task-pane"]')).toBeVisible({ timeout: 30_000 })
    await expect(page).toHaveURL(/selected=/)
    const first = page.url()

    // J moves to the next task, K back; the detail changes without a page change
    await page.locator('body').click({ position: { x: 5, y: 5 } })
    await page.keyboard.press('j')
    await expect(page).not.toHaveURL(first)
    // the other task has opened, with its own decision buttons and no form open
    await expect(page.locator('[data-slot="action-bar"] [data-action="approve"]')).toBeVisible({
      timeout: 30_000,
    })
    expect(await page.locator('[data-slot="action-bar"] form').count()).toBe(0)
    await page.locator('body').click({ position: { x: 5, y: 5 } })
    await page.keyboard.press('k')
    await expect(page).toHaveURL(first)

    // typing in the search box does not trigger a key
    const search = page.getByRole('searchbox')
    await search.fill('a')
    await expect(page.getByRole('button', { name: 'নিশ্চিত করুন' })).toHaveCount(0)

    const approve = page.locator('[data-slot="action-bar"] [data-action="approve"]')
    const decide = async () => {
      // the key does nothing until the task has arrived with its buttons
      await expect(approve).toBeVisible({ timeout: 30_000 })
      await page.locator('body').click({ position: { x: 5, y: 5 } })
      await page.keyboard.press('a')
      await page.getByLabel('মন্তব্য (ঐচ্ছিক)').fill('পরীক্ষা অনুমোদন')
      await page.getByRole('button', { name: 'নিশ্চিত করুন' }).click()
    }
    await page.goto(`/officer/approvals?view=all&q=${tag}`)
    await expect(items).toHaveCount(2, { timeout: 30_000 })
    await decide()
    await expect(items).toHaveCount(1, { timeout: 30_000 })
    // the list moved on to the other task by itself
    await expect(page.locator('[data-slot="task-pane"]')).toBeVisible()
    await decide()

    for (const app of apps) {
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
    }
  } finally {
    await revokeRoles(page, me, grants)
  }
})

test('the vehicles register is filtered by a facet and the chip takes it off', async ({ page }) => {
  await page.goto('/officer/vehicles?ui=poth')
  await expect(page.locator('html')).toHaveAttribute('data-ui', 'poth')
  const column = page.locator('[data-slot="facet-column"]').first()
  await expect(column).toBeVisible({ timeout: 30_000 })
  const asked = page.waitForRequest(
    (r) =>
      r.url().includes('/fleet/vehicles/') &&
      r.url().includes('capacity=4') &&
      r.url().includes('page_size=25'),
  )
  await column.getByRole('button', { name: /^৪/ }).click()
  await asked
  const chips = page.getByRole('list', { name: 'প্রয়োগ করা ফিল্টার' })
  await expect(chips.getByRole('button')).toHaveCount(1)
  await chips.getByRole('button').click()
  await expect(chips).toHaveCount(0)
})
