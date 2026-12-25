import { randomBytes, randomInt } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { banglaTag, apiJson } from './helpers'
import { grantRoles, makeDriver, revokeRoles } from './workflow-helpers'

// 360° profiles (P2.4). The e2e officer has role `admin`, which cannot create vehicles or persons,
// so the test temporarily gives it the `officer` role and ends that assignment at the end.
// Persons and vehicles are history and never deleted: each run adds a few synthetic rows with
// unique numbers (NIDs start with 999).

const nid = () => `999${String(randomInt(1, 9_000_000)).padStart(7, '0')}`.replace(/0000$/, '1111')

type Id = { id: string }

test('vehicle, owner and driver profiles, the driver card and the global search', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const chassis = `E2E-PR-${tag}`

  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const me = (await apiJson(page, 'GET', '/iam/me/')).data as { id: string }
  const rolesData = (await apiJson(page, 'GET', '/iam/roles/')).data as
    Array<{ id: string; code: string }> | { results: Array<{ id: string; code: string }> }
  const roles = Array.isArray(rolesData) ? rolesData : rolesData.results
  const officer = roles.find((r) => r.code === 'officer')
  const grant = await apiJson(page, 'POST', `/iam/users/${me.id}/roles/`, {
    role_id: officer?.id,
    scope_type: 'ALL',
    scope_ids: [],
    valid_from: null,
    valid_to: null,
  })
  expect(grant.status).toBe(201)
  const assignmentId = (grant.data as Id).id

  try {
    const person = async (label: string, over: Record<string, unknown>) => {
      const r = await apiJson(page, 'POST', '/person/persons/', {
        nid: nid(),
        name_bn: banglaTag(`পরীক্ষা ${label} ${tag}`),
        name_en: `E2E ${label} ${tag}`,
        date_of_birth: '1988-03-12',
        gender: 'MALE',
        mobile: '01712344521',
        ...over,
      })
      expect(r.status).toBe(201)
      return (r.data as Id).id
    }
    const ownerNid = nid()
    const ownerId = await person('owner', { nid: ownerNid, as_owner: true })
    const desk = await grantRoles(page, ['data_entry_operator'])
    const driverId = await makeDriver(page, {
      nid: nid(),
      name_bn: banglaTag(`পরীক্ষা driver ${tag}`),
      name_en: `E2E driver ${tag}`,
    })
    await revokeRoles(page, desk.me, desk.grants)
    const vehicle = await apiJson(page, 'POST', '/fleet/vehicles/', {
      owner_person: ownerId,
      acquired_by: 'MIGRATION',
      chassis_no: chassis,
      motor_no: `E2E-PM-${tag}`,
      passenger_capacity: 4,
    })
    expect(vehicle.status).toBe(201)
    const vehicleId = (vehicle.data as Id).id
    const assigned = await apiJson(page, 'POST', `/fleet/vehicles/${vehicleId}/assign-driver/`, {
      driver_person: driverId,
      shift: 'DAY',
    })
    expect(assigned.status).toBe(200)

    // 1) vehicle profile: sections, "not registered", later parts as dashes (fitness says there is no certificate yet), owner and driver links
    await page.goto(`/officer/vehicles/${vehicleId}`)
    await expect(
      page.getByRole('heading', { name: chassis.replace(/-/g, ''), level: 2 }),
    ).toBeVisible({ timeout: 30_000 })
    await expect(page.getByText('নিবন্ধিত নয়').first()).toBeVisible()
    await expect(page.getByRole('region', { name: 'নিবন্ধন' })).toContainText('—')
    await expect(page.getByRole('region', { name: 'পাওনা' })).toContainText('কোনো বকেয়া নথিভুক্ত নেই')
    await expect(page.getByRole('region', { name: 'ফিটনেস' })).toContainText(
      'এখনও কোনো ফিটনেস সনদ নেই',
    )
    const ownerRegion = page.getByRole('region', { name: 'মালিক', exact: true })
    await expect(
      ownerRegion.getByRole('link', { name: banglaTag(`পরীক্ষা owner ${tag}`) }),
    ).toBeVisible()
    await expect(page.getByRole('region', { name: 'ইতিহাস' })).toContainText('যানবাহন নিবন্ধিত')

    // 2) owner profile through the link: the NID meter and the vehicle list
    await ownerRegion.getByRole('link', { name: banglaTag(`পরীক্ষা owner ${tag}`) }).click()
    await expect(page).toHaveURL(new RegExp(`/officer/owners/${ownerId}$`))
    await expect(page.getByRole('progressbar')).toBeVisible()
    await expect(page.getByRole('link', { name: chassis.replace(/-/g, '') })).toBeVisible()

    // 3) driver profile: issue a card, then re-issue it with a reason
    await page.goto(`/officer/drivers/${driverId}`)
    const card = page.getByRole('region', { name: 'চালক পরিচয়পত্র' })
    await expect(card).toContainText('ইস্যু হয়নি', { timeout: 30_000 })
    await card.getByRole('button', { name: 'কার্ড ইস্যু করুন' }).click()
    await expect(card).toContainText('সচল', { timeout: 30_000 })
    const link = (await apiJson(page, 'GET', `/person/drivers/${driverId}/card-pdf/`)).data as {
      url: string
    }
    expect(link.url).toMatch(/^https?:\/\//)
    await card.getByRole('button', { name: 'কার্ড পুনরায় ইস্যু' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('radio', { name: 'হারানো' }).check()
    await dialog.getByRole('textbox').fill('পরীক্ষার জন্য হারানো')
    await dialog.getByRole('button', { name: 'কার্ড পুনরায় ইস্যু' }).click()
    const history = card.getByRole('list', { name: 'কার্ডের ইতিহাস' })
    await expect(history).toContainText('পরীক্ষার জন্য হারানো', { timeout: 30_000 })
    await expect(history.getByText('সচল')).toHaveCount(1)

    // 4) global search: Ctrl+K, by chassis, by the driver number, and by the full NID (POST only)
    await page.goto('/officer/')
    await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
    await page.keyboard.press('Control+k')
    const box = page.getByRole('combobox')
    await expect(box).toBeFocused()
    await box.fill(chassis)
    await expect(
      page.getByRole('option', { name: new RegExp(chassis.replace(/-/g, ''), 'i') }),
    ).toBeVisible({
      timeout: 15_000,
    })
    const urls: string[] = []
    page.on('request', (req) => urls.push(req.url()))
    await box.fill(ownerNid)
    await expect(
      page.getByRole('option', {
        name: new RegExp(`owner ${tag}|${banglaTag(`পরীক্ষা owner ${tag}`)}`),
      }),
    ).toBeVisible({
      timeout: 15_000,
    })
    expect(urls.some((u) => u.includes(ownerNid))).toBe(false) // never in an address
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(new RegExp(`/officer/owners/${ownerId}$`))
  } finally {
    await apiJson(page, 'DELETE', `/iam/users/${me.id}/roles/${assignmentId}/`)
  }
})
