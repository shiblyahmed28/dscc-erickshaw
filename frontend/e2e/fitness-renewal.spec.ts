import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { issueViaApi, grantRoles, revokeRoles, submitCounterApplication } from './workflow-helpers'

// P4.1 / W6.3 (the X9.1 brief §5 table, "police_fitness", the renewal leg).
//
// What a browser session of a DSCC officer can drive: a vehicle whose fitness certificate is valid
// cannot be renewed early. The status says so and when the window opens, and the counter's start
// is refused with no application made.
//
// The rest of the chain (fee → booking → inspection → countersign → the new certificate) needs the
// renewal window opened, and the window is a **Police** setting (``FITNESS_RENEWAL_REMINDER_DAYS``)
// that a DSCC administrator may not change (hard rule 21; the permission ceiling stops a workaround
// through a custom role). That chain is covered by the backend suite
// (``apps/workflow/tests/test_w63.py``, with the clock moved) — see TODO.md, X9.1 gaps.

test('a fitness renewal is refused while the certificate is far from its end', async ({ page }) => {
  test.setTimeout(300_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'police_inspector',
    'police_countersigner',
  ])
  try {
    const app = await submitCounterApplication(page, tag)
    const registrationId = await issueViaApi(page, app)
    const url = `/fleet/registrations/${registrationId}/fitness-renewal/`

    const status = (await apiJson(page, 'GET', url)).data as {
      state: string
      can_start: boolean
      blocked_by: string
      opens_on: string | null
      valid_until: string
      open_application: unknown
    }
    expect(status.state, 'the new certificate is valid').toBe('VALID')
    expect(status.can_start).toBe(false)
    expect(status.blocked_by).toBe('FITNESS_RENEWAL_TOO_EARLY')
    expect(status.opens_on, 'it says when the window opens').toBeTruthy()
    expect((status.opens_on ?? '') < status.valid_until, 'the window opens before the end').toBe(
      true,
    )

    const refused = await apiJson(page, 'POST', url)
    expect(refused.status, JSON.stringify(refused.data)).toBeGreaterThanOrEqual(400)
    expect(refused.status).toBeLessThan(500)
    const after = (await apiJson(page, 'GET', url)).data as { open_application: unknown }
    expect(after.open_application, 'no renewal was started').toBeNull()
  } finally {
    await revokeRoles(page, me, grants)
  }
})
