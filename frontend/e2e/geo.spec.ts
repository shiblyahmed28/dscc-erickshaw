import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'

// Geography journey (P1.3): zone colour contrast, moving wards, restricted road upload.
// Runs as the e2e officer (role `admin`). Everything it changes is put back at the end.

const GEO = '/officer/settings/geography'

test('zone colour contrast, ward move with audit, restricted road upload, public zones', async ({
  page,
  request,
}) => {
  test.setTimeout(180_000)
  await page.goto(GEO)
  const z3 = page.getByRole('article', { name: 'Z3' })
  await expect(z3).toBeVisible({ timeout: 30_000 })
  const original = await z3.getByLabel('রঙের কোড (#RRGGBB)').inputValue()

  // 1) a light colour is refused with the contrast ratio; a dark one is saved and shown
  await z3.getByLabel('রঙের কোড (#RRGGBB)').fill('#FFF3A0')
  await expect(z3.getByTestId('contrast')).toContainText('কনট্রাস্ট')
  await z3.getByRole('button', { name: 'অঞ্চল সংরক্ষণ' }).click()
  await expect(z3.getByRole('alert')).toContainText('কনট্রাস্ট')
  await z3.getByLabel('রঙের কোড (#RRGGBB)').fill('#4B2A8C')
  await z3.getByRole('button', { name: 'অঞ্চল সংরক্ষণ' }).click()
  await expect(page.getByText('অঞ্চল সংরক্ষিত হয়েছে')).toBeVisible()
  const zones = (await apiJson(page, 'GET', '/geo/op-zones/')).data as Array<{
    code: string
    colour_hex: string
    id: string
  }>
  expect(zones.find((z) => z.code === 'Z3')?.colour_hex).toBe('#4B2A8C')

  const z3Id = zones.find((z) => z.code === 'Z3')?.id ?? ''
  const z4Id = zones.find((z) => z.code === 'Z4')?.id ?? ''
  let moved: string[] = []
  const tag = randomBytes(3).toString('hex')
  const roadName = `E2E road ${tag}`
  const roadNameBn = `পরীক্ষা সড়ক ${tag}`
  try {
    // 2) move three wards from Z4 to Z3; both zones change and the audit log shows it
    await page.getByLabel('অঞ্চল দেখুন').selectOption('Z4')
    const boxes = page.getByRole('checkbox', { name: /^ওয়ার্ড ওয়ার্ড/ })
    await expect(boxes.first()).toBeVisible()
    for (let i = 0; i < 3; i++) await boxes.nth(i).check()
    await expect(page.getByText('৩টি বাছাই')).toBeVisible()
    const wards = (await apiJson(page, 'GET', '/geo/wards/?zone=Z4')).data as Array<{ id: string }>
    moved = wards.slice(0, 3).map((w) => w.id)
    await page.getByRole('button', { name: 'অঞ্চলে সরান…' }).click()
    await page.getByRole('dialog').getByLabel('নতুন অঞ্চল').selectOption(z3Id)
    await page.getByRole('dialog').getByRole('button', { name: 'সরান' }).click()
    await expect(page.getByText('৩টি ওয়ার্ড সরানো হয়েছে')).toBeVisible()
    const after = (await apiJson(page, 'GET', '/geo/op-zones/')).data as Array<{
      code: string
      ward_count: number
    }>
    expect(after.find((z) => z.code === 'Z4')?.ward_count).toBe(9)
    await page.goto('/officer/admin/audit')
    await page.getByLabel('বিষয় (যেমন core.file)').fill('geo.ward')
    await page.getByRole('button', { name: 'খুঁজুন' }).click()
    await expect(
      page.getByRole('table', { name: 'অডিট লগ' }).getByText('geo.ward').first(),
    ).toBeVisible()

    // 3) restricted roads: a far-away shape is refused, a LineString inside the area is saved
    await page.goto(GEO)
    await page.getByRole('tab', { name: 'নিষিদ্ধ সড়ক' }).click()
    await page.getByRole('button', { name: 'নতুন' }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByLabel('নাম (বাংলা)').fill(roadNameBn)
    await dialog.getByLabel('নাম (ইংরেজি)').fill(roadName)
    const far = {
      type: 'LineString',
      coordinates: [
        [10, 10],
        [11, 11],
      ],
    }
    await dialog.getByLabel('অথবা জিওজেসন পেস্ট করুন').fill(JSON.stringify(far))
    await dialog.getByRole('button', { name: 'সংরক্ষণ' }).click()
    await expect(dialog.getByRole('alert')).toContainText('বাইরে')
    const inside = {
      type: 'LineString',
      coordinates: [
        [90.4, 23.71],
        [90.42, 23.72],
      ],
    }
    await dialog.getByLabel('অথবা জিওজেসন পেস্ট করুন').fill(JSON.stringify(inside))
    await expect(dialog.getByText(/আকৃতি পড়া হয়েছে/)).toBeVisible()
    await dialog.getByRole('button', { name: 'সংরক্ষণ' }).click()
    await expect(page.getByRole('cell', { name: roadNameBn })).toBeVisible()
    // drawn red and dashed (the shape may sit outside the current map view, so check the style)
    await expect(page.locator('.leaflet-container path[stroke="#D62839"]').first()).toHaveAttribute(
      'stroke-dasharray',
      '8 6',
    )
  } finally {
    // put everything back: wards to Z4, colour to the original, road switched off
    if (moved.length)
      await apiJson(page, 'POST', '/geo/wards/assign/', { zone: z4Id, wards: moved })
    await apiJson(page, 'PATCH', `/geo/op-zones/${z3Id}/`, { colour_hex: original })
    const roads = (await apiJson(page, 'GET', '/geo/restricted-roads/')).data as Array<{
      id: string
      name_en: string
    }>
    for (const r of roads.filter((x) => x.name_en === roadName))
      await apiJson(page, 'PATCH', `/geo/restricted-roads/${r.id}/`, { is_active: false })
  }

  // 4) public zones: no login, colours included
  const res = await request.get('/api/v1/public/zones/')
  expect(res.status()).toBe(200)
  const body = (await res.json()) as Array<{ code: string; colour_hex: string }>
  expect(body.map((z) => z.code)).toEqual(['Z1', 'Z2', 'Z3', 'Z4'])
})
