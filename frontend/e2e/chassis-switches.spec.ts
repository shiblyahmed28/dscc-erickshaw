import { randomBytes } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import { apiJson, deleteKeycloakUser, findKeycloakUserId, registerCitizen } from './helpers'
import {
  applicationDetail,
  approveTask,
  grantRoles,
  makeChassis,
  reachFinalApproval,
  reachInspection,
  revokeRoles,
  submitCounterApplication,
} from './workflow-helpers'

// X16: the chassis protections are tick boxes in Master Settings. Three checks of the whole path:
//  1. every protection off: a citizen finds a chassis by its number alone (no sale code);
//  2. "allow chassis numbers that are not in the system": a typed chassis goes through the counter,
//     carries the red flag to the approver, who adds it to the master, and the application issues;
//  3. the settings page: an administrator turns everything off, the banner shows, switches one
//     back on, and the citizen is asked for the sale code again.
// Each test restores the switches it changed (the dev database is shared by all specs).

const SWITCHES = [
  'CHASSIS_PROTECT_SALE_CODE',
  'CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS',
  'CHASSIS_PROTECT_FREEZE_ON_DUPLICATE',
  'CHASSIS_PROTECT_QUOTA',
  'CHASSIS_PROTECT_COMPONENTS',
  'CHASSIS_PROTECT_MANUFACTURER_LICENCE',
  'CHASSIS_PROTECT_INSPECTION_SERIALS',
  'CHASSIS_PROTECT_CHIP',
]

async function setSwitch(page: Page, key: string, value: boolean, reason = 'X16 e2e') {
  const r = await apiJson(page, 'POST', `/core/settings/${key}/versions/`, { value, reason })
  expect(r.status, `${key}: ${JSON.stringify(r.data)}`).toBeLessThan(300)
}

async function restore(page: Page) {
  for (const key of SWITCHES) await setSwitch(page, key, true, 'X16 e2e: restored')
  await setSwitch(page, 'CHASSIS_ALLOW_UNKNOWN', false, 'X16 e2e: restored')
}

async function officer(page: Page) {
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
}

test('with every protection off a citizen finds a chassis by its number alone', async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  await officer(page)
  const chassis = await makeChassis(page, tag, 'S1')
  const citizenEmail = `sw.${tag}@example.com`
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  let firstClaimAt = 0
  try {
    await setSwitch(page, 'CHASSIS_PROTECT_SALE_CODE', false)
    const citizen = await context.newPage()
    await registerCitizen(citizen, citizenEmail, `পরীক্ষা ক্রেতা ${tag}`)
    const claim = async (body: Record<string, string>) =>
      (await apiJson(citizen, 'POST', '/citizen/chassis/', body)).data as {
        found: boolean
        claim_token?: string
      }
    firstClaimAt = Date.now()
    const policy = (await apiJson(citizen, 'GET', '/citizen/chassis-policy/')).data as {
      sale_code_required: boolean
    }
    expect(policy.sale_code_required).toBe(false)
    const found = await claim({ chassis_no: chassis.number, sale_code: '' })
    expect(found.found, 'found by the number alone').toBe(true)
    // a number that does not exist is still the same neutral refusal
    expect((await claim({ chassis_no: `NOPE-${tag}-9`, sale_code: '' })).found).toBe(false)
    // switched back on, the same request is refused again: the code is asked
    await setSwitch(page, 'CHASSIS_PROTECT_SALE_CODE', true)
    const refused = await claim({ chassis_no: chassis.number, sale_code: '' })
    expect(refused.found, 'the sale code is asked again').toBe(false)
  } finally {
    await restore(page)
    if (firstClaimAt)
      await expect
        .poll(() => Date.now() - firstClaimAt >= 61_000, { timeout: 70_000, intervals: [1000] })
        .toBe(true)
    await context.close()
    await deleteKeycloakUser(await findKeycloakUserId(citizenEmail))
  }
})

test('a chassis typed by hand carries a flag to the approver, who adds it to the master', async ({
  page,
}) => {
  test.setTimeout(480_000)
  const tag = randomBytes(3).toString('hex')
  await officer(page)
  const { me, grants } = await grantRoles(page, [
    'data_entry_operator',
    'officer',
    'police_inspector',
    'police_countersigner',
    'cro',
  ])
  try {
    const models = (await apiJson(page, 'GET', '/workflow/wizard/models/')).data as Array<{
      manufacturer: string
      model_name: string
    }>
    const model = models[0]
    const typed = {
      chassis_no: `S2-CH-${tag}`.toUpperCase(),
      motor_no: `S2-MT-${tag}`.toUpperCase(),
      manufacturer_name_text: 'স্থানীয় প্রস্তুতকারক',
      model_name_text: `LM-${tag}`,
      body_colour: 'Blue',
      manufacture_year: 2026,
      passenger_capacity: 4,
    }
    const vehicleStep = { mode: 'new', manual: typed, vehicle: {}, photos: {} }

    await setSwitch(page, 'CHASSIS_ALLOW_UNKNOWN', true)

    const app = await submitCounterApplication(page, tag, undefined, {}, vehicleStep)
    const detail = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      flags: string[]
      chassis_review: { not_in_master: boolean } | null
    }
    expect(detail.flags, 'the red flag').toContain('CHASSIS_NOT_IN_MASTER')
    expect(detail.chassis_review?.not_in_master).toBe(true)

    // the application list shows the flag, and so does the report
    const listed = (
      await apiJson(page, 'GET', `/workflow/applications/?q=${encodeURIComponent(app.no)}`)
    ).data as { results: Array<{ application_no: string; flags: string[] }> }
    expect(listed.results.find((r) => r.application_no === app.no)?.flags).toContain(
      'CHASSIS_NOT_IN_MASTER',
    )

    await reachInspection(page, app)
    await reachFinalApproval(page, app)

    // the approver must answer the question; without it the approval is refused
    const task = await (async () => {
      const rows = (
        (
          await apiJson(
            page,
            'GET',
            `/workflow/approval-tasks/?view=unclaimed&q=${app.no}&page_size=50`,
          )
        ).data as { results: Array<{ id: string; step: { role_code: string } }> }
      ).results
      return rows.find((r) => r.step.role_code === 'cro')?.id as string
    })()
    expect(task).toBeTruthy()
    const blind = await apiJson(page, 'POST', `/workflow/approval-tasks/${task}/approve/`, {
      comment: 'ok',
    })
    expect(blind.status, 'the add-to-master answer is required').toBeGreaterThanOrEqual(400)

    await approveTask(page, app.no, 'cro', {
      comment: 'ok',
      chassis_decision: { add_to_master: true, manufacturer: model?.manufacturer },
    })
    await expect
      .poll(async () => (await applicationDetail(page, app.id)).state, {
        timeout: 90_000,
        intervals: [1000],
      })
      .toMatch(/^(READY_FOR_COLLECTION|COLLECTED)$/)
    const after = (await apiJson(page, 'GET', `/workflow/applications/${app.id}/`)).data as {
      chassis_review: { decision: string } | null
    }
    expect(after.chassis_review?.decision).toBe('ADD_TO_MASTER')
    // the chassis is now in the master (searchable by number)
    const found = (
      await apiJson(page, 'GET', `/fleet/chassis/?q=${encodeURIComponent(typed.chassis_no)}`)
    ).data as { results: Array<{ chassis_no: string }> }
    expect(found.results.length).toBeGreaterThan(0)
  } finally {
    await setSwitch(page, 'CHASSIS_ALLOW_UNKNOWN', false, 'X16 e2e: restored')
    await revokeRoles(page, me, grants)
  }
})

test('the administrator turns every protection off on the settings page and the banner shows', async ({
  page,
}) => {
  test.setTimeout(240_000)
  await officer(page)
  try {
    await page.goto('/officer/settings')
    await page.getByRole('tab', { name: /প্রস্তুতকারক|Manufacturer/ }).click()
    await expect(page.getByText('চেসিস সুরক্ষা').first()).toBeVisible({ timeout: 20_000 })
    await expect(page.getByText('এগুলো সবসময় চালু থাকে')).toBeVisible()

    await page.getByRole('button', { name: 'সব সুরক্ষা বন্ধ করুন' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByTestId('turn-off-list').getByRole('listitem').first()).toBeVisible()
    await dialog.getByRole('textbox').fill('X16 e2e: the settings walk')
    await dialog.getByRole('button', { name: 'সব সুরক্ষা বন্ধ করুন' }).click()

    await expect(page.getByTestId('chassis-protection-banner').first()).toBeVisible({
      timeout: 20_000,
    })
    const state = (await apiJson(page, 'GET', '/fleet/chassis-policy/')).data as {
      off: unknown[]
    }
    expect(state.off.length).toBe(SWITCHES.length)

    // the officer dashboard carries the same banner
    await page.goto('/officer/')
    await expect(page.getByTestId('chassis-protection-banner')).toBeVisible({ timeout: 20_000 })

    // one switch back on through the API: the banner lists one fewer
    await setSwitch(page, 'CHASSIS_PROTECT_SALE_CODE', true)
    const after = (await apiJson(page, 'GET', '/fleet/chassis-policy/')).data as { off: unknown[] }
    expect(after.off.length).toBe(SWITCHES.length - 1)
  } finally {
    await restore(page)
  }
})
