import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson, deleteKeycloakUser, findKeycloakUserId, registerCitizen } from './helpers'
import { makeChassis } from './workflow-helpers'

// X5.4 (the X9.1 brief §5 table, the "cross-cutting" row): the chassis freeze. Wrong sale codes
// from a citizen freeze the chassis; the officer sees it frozen and cannot pick it; the citizen is
// never told (the answer stays neutral); the officer lifts the freeze with a reason and the right
// code then works again.

test('wrong sale codes freeze a chassis, the officer sees it, the citizen is not told, then it is lifted', async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const chassis = await makeChassis(page, tag, 'FZ')

  // the chassis check is limited to 10 a minute **per address** (CHASSIS_LOOKUP_RATE), shared by
  // every spec: this one leaves the window clean for the next
  let firstClaimAt = 0
  const citizenEmail = `fz.${tag}@example.com`
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  try {
    const citizen = await context.newPage()
    await registerCitizen(citizen, citizenEmail, `পরীক্ষা ক্রেতা ${tag}`)
    const claim = async (saleCode: string) =>
      (
        await apiJson(citizen, 'POST', '/citizen/chassis/', {
          chassis_no: chassis.number,
          sale_code: saleCode,
        })
      ).data as { found: boolean; message_en?: string }

    // ---- five wrong codes freeze it (CHASSIS_FAILED_ATTEMPTS_FREEZE); each answer is neutral
    firstClaimAt = Date.now()
    const refusals = new Set<string>()
    for (let i = 0; i < 5; i += 1) {
      const answer = await claim(`WRONG-${tag}-${i}`)
      expect(answer.found).toBe(false)
      refusals.add(answer.message_en ?? '')
    }
    expect(refusals.size, 'every refusal says the same thing').toBe(1)

    // ---- the officer sees it frozen and cannot pick it
    const rowOf = async () => {
      const data = (
        await apiJson(
          page,
          'GET',
          `/workflow/wizard/chassis/?q=${encodeURIComponent(chassis.number)}`,
        )
      ).data as { results: { id: string; selectable: boolean; reason: string }[] }
      return data.results.find((r) => r.id === chassis.id)
    }
    await expect.poll(async () => (await rowOf())?.reason).toBe('CHASSIS_FROZEN')
    expect((await rowOf())?.selectable).toBe(false)

    // ---- the citizen with the **right** code learns nothing: the same neutral answer
    const frozenAnswer = await claim(chassis.saleCode)
    expect(frozenAnswer.found, 'a frozen chassis is not handed to a citizen').toBe(false)
    expect([...refusals][0], 'the same words as any other refusal').toBe(frozenAnswer.message_en)

    // ---- the officer lifts the freeze, with a reason; without one it is refused
    const noReason = await apiJson(page, 'POST', `/fleet/chassis/${chassis.id}/unfreeze/`, {
      reason: '',
    })
    expect(noReason.status).toBeGreaterThanOrEqual(400)
    const lifted = await apiJson(page, 'POST', `/fleet/chassis/${chassis.id}/unfreeze/`, {
      reason: `X9.1 ${tag}: the buyer was identified at the counter`,
    })
    expect(lifted.status, JSON.stringify(lifted.data)).toBeLessThan(300)
    expect((await rowOf())?.reason).not.toBe('CHASSIS_FROZEN')
    expect((await claim(chassis.saleCode)).found, 'the right code works again').toBe(true)
  } finally {
    if (firstClaimAt)
      await expect
        .poll(() => Date.now() - firstClaimAt >= 61_000, { timeout: 70_000, intervals: [1000] })
        .toBe(true)
    await context.close()
    await deleteKeycloakUser(await findKeycloakUserId(citizenEmail))
  }
})
