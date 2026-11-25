import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { MAILPIT } from './helpers'
import { grantRoles, revokeRoles, submitCounterApplication } from './workflow-helpers'

// E9 (P3.6): submitting an application emails the owner in Bangla (Mailpit) and gives the
// reviewers an in-app notification; the bell shows it and "mark all read" clears it.
// Needs the worker running (docker compose restart worker beat after a code change).

test('submitting an application emails the owner in Bangla and fills the bell', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const email = `e9-${tag}@example.com`
  await page.goto('/officer/')
  await expect(page.getByRole('navigation')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator', 'verification_officer'])
  try {
    const app = await submitCounterApplication(page, tag, email)

    // the owner's email arrives in Mailpit, in Bangla, with the application number
    let subject = ''
    let text = ''
    await expect
      .poll(
        async () => {
          const list = (await (
            await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${email}`)}`)
          ).json()) as { messages: { ID: string; Subject: string }[] }
          const m = list.messages[0]
          if (!m) return false
          subject = m.Subject
          text = (
            (await (await fetch(`${MAILPIT}/api/v1/message/${m.ID}`)).json()) as { Text: string }
          ).Text
          return true
        },
        { timeout: 90_000, intervals: [1000] },
      )
      .toBe(true)
    expect(subject).toContain(app.no)
    expect(text).toMatch(/[ঀ-৿]/)
    expect(text).not.toMatch(/\b\d{10,17}\b/) // no NID or mobile number in the body

    // the reviewer (the e2e officer) has an unread in-app notification; the bell shows it
    await page.reload()
    const count = page.getByTestId('bell-count')
    await expect(count).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: /বিজ্ঞপ্তি|Notifications/ }).click()
    await expect(page.getByRole('menuitem').first()).toContainText(app.no)
    await page.getByRole('button', { name: /সব পড়া হয়েছে|Mark all as read/ }).click()
    await expect(count).toBeHidden()
  } finally {
    await revokeRoles(page, me, grants)
  }
})
