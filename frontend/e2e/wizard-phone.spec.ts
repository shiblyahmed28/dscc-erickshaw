import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'

// X11: on a phone the assistant's round button covered the edge of the counter wizard's save
// button. At the end of the page nothing in the wizard's button row may lie under it.
test("the chat button covers none of the wizard's buttons on a phone", async ({ page }) => {
  test.setTimeout(120_000)
  await page.goto('/officer/')
  await expect(page.getByRole('main')).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['data_entry_operator'])
  let id = ''
  try {
    const draft = await apiJson(page, 'POST', '/workflow/drafts/', {
      type: 'NEW',
      basic: { name_bn: 'পরীক্ষা ক্রেতা', name_en: 'E5 Buyer', mobile: '01712344521' },
    })
    expect(draft.status).toBe(201)
    id = (draft.data as { id: string }).id
    const sold = await apiJson(page, 'POST', `/workflow/drafts/${id}/sell/`, {
      method: 'COUNTER',
      receipt_no: `W-${randomBytes(3).toString('hex')}`,
    })
    expect(sold.status).toBe(200)

    for (const width of [360, 390]) {
      await page.setViewportSize({ width, height: 780 })
      await page.goto(`/officer/applications/drafts/${id}/vehicle`)
      const save = page.getByRole('button', { name: 'খসড়া সংরক্ষণ' })
      await expect(save).toBeVisible({ timeout: 30_000 })
      const chat = page.locator('[data-slot="assistant-button"]')
      await expect(chat).toBeVisible()
      await page.waitForLoadState('networkidle')
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
      if (process.env.E2E_SHOT) await page.screenshot({ path: `/tmp/shots/wizard-${width}.png` })
      // the account button of the top bar was squeezed to a sliver
      const avatar = page.locator('[data-slot="avatar"]')
      if ((await avatar.count()) > 0) {
        const shape = await avatar.boundingBox()
        expect(shape?.width ?? 0, `${width} px`).toBeGreaterThan(32)
        expect((shape?.x ?? 0) + (shape?.width ?? 0)).toBeLessThan(width)
        expect(await page.evaluate('document.documentElement.scrollWidth')).toBeLessThanOrEqual(
          width,
        )
      }
      const round = await chat.boundingBox()
      const row = save.locator('xpath=..').locator('button, a')
      expect(await row.count()).toBeGreaterThan(2)
      for (const item of await row.all()) {
        const box = await item.boundingBox()
        if (!box || !round) throw new Error('a button of the wizard is not drawn')
        const apart =
          box.x + box.width <= round.x ||
          box.y + box.height <= round.y ||
          box.y >= round.y + round.height
        expect(apart, `${width} px: ${JSON.stringify({ box, round })}`).toBe(true)
      }
    }
  } finally {
    if (id)
      await apiJson(page, 'POST', `/workflow/drafts/${id}/withdraw/`, { reason: 'e2e cleanup' })
    await revokeRoles(page, me, grants)
  }
})
