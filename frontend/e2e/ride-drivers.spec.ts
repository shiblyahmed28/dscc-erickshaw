import { expect, test, type Page } from '@playwright/test'
import { apiJson, CITIZEN_URL } from './helpers'

// RD1.2: a person signs in to the ride app with a code, proves a driving licence with a second
// code, and the owner of an e-rickshaw gives a third one. The app has no screens yet, so its part
// goes through its API; the officer's pages are walked in the browser: the driver is suspended,
// reinstated and unlinked, and the account is found by its mobile and signed out. At the end the
// account is deleted (this frees the licence) and the settings have their old values.

const RIDE = `${CITIZEN_URL}/api/v1/ride`
const SETTINGS = { RIDE_ENABLED: true, RIDE_DRIVER_AUTO_APPROVE: true }

async function put(page: Page, key: string, value: unknown) {
  const r = await apiJson(page, 'POST', `/core/settings/${key}/versions/`, {
    value,
    reason: 'e2e: ride drivers',
  })
  expect(r.status, JSON.stringify(r.data)).toBeLessThan(300)
}

/** The newest text sent after `after` that holds a ride code. */
async function smsCode(page: Page, after: number): Promise<string> {
  for (let i = 0; i < 40; i++) {
    const { results } = (await apiJson(page, 'GET', '/notify/dev/sms-outbox/')).data as {
      results: { id: number; text: string }[]
    }
    const hit = results.find((m) => m.id > after && /(code|OTP) \d{6}/i.test(m.text))
    const code = hit && /(?:code|OTP) (\d{6})/i.exec(hit.text)?.[1]
    if (code) return code
    await page.waitForTimeout(500)
  }
  throw new Error('no ride code was sent')
}
const lastSms = async (page: Page) =>
  ((await apiJson(page, 'GET', '/notify/dev/sms-outbox/')).data as { results: { id: number }[] })
    .results[0]?.id ?? 0

test('a driver joins with the owner’s code, and an officer manages the driver', async ({
  page,
}) => {
  test.setTimeout(180_000)
  await page.goto('/officer/ride/drivers')
  await expect(
    page.getByRole('heading', { name: 'যাত্রার চালক', exact: true, level: 2 }),
  ).toBeVisible({ timeout: 30_000 })
  const all = (await apiJson(page, 'GET', '/core/settings/')).data as {
    settings: { key: string; value: unknown }[]
  }
  const was = (key: string) => all.settings.find((s) => s.key === key)?.value

  let token = ''
  const app = async (method: string, path: string, body?: unknown) => {
    const r = await page.request.fetch(`${RIDE}/${path}`, {
      method,
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      data: body,
    })
    const text = await r.text()
    return { status: r.status(), data: text ? (JSON.parse(text) as Record<string, unknown>) : {} }
  }
  /** Takes a step that sends a text, then gives the code. */
  const withCode = async (start: () => Promise<{ status: number; data: unknown }>) => {
    const before = await lastSms(page)
    const r = await start()
    expect(r.status, JSON.stringify(r.data)).toBe(204)
    return smsCode(page, before)
  }

  try {
    for (const [key, value] of Object.entries(SETTINGS)) await put(page, key, value)

    // ---- 1) sign in
    const mobile = `017${String(Date.now()).slice(-8)}`
    const code = await withCode(() => app('POST', 'auth/otp/start/', { mobile }))
    const session = await app('POST', 'auth/otp/verify/', {
      mobile,
      code,
      device_id: `e2e-${Date.now()}`,
      platform: 'ANDROID',
    })
    expect(session.status, JSON.stringify(session.data)).toBe(200)
    token = String(session.data.access_token)

    // ---- 2) the licence: one that no account drives under yet
    const licences = (
      (await apiJson(page, 'GET', '/licensing/licences/?kind=DRIVING&status=ACTIVE&page_size=50'))
        .data as { results: { licence_no: string; holder_person: string }[] }
    ).results
    let licence = ''
    for (const l of licences.sort(() => Math.random() - 0.5)) {
      const person = await apiJson(page, 'GET', `/person/persons/${l.holder_person}/`)
      const born = (person.data as { date_of_birth?: string }).date_of_birth
      if (person.status !== 200 || !born) continue
      const before = await lastSms(page)
      const r = await app('POST', 'driver/onboard/licence/', {
        licence_no: l.licence_no,
        date_of_birth: born,
      })
      if (r.status !== 204) continue // no mobile, or asked too often in this hour
      const done = await app('POST', 'driver/onboard/licence/verify/', {
        code: await smsCode(page, before),
      })
      if (done.status !== 200) continue
      licence = l.licence_no
      break
    }
    expect(licence, 'a driving licence for this run').not.toBe('')

    // ---- 3) the e-rickshaw: the owner's code
    const cars = (
      (await apiJson(page, 'GET', '/fleet/registrations/?status=ACTIVE&page_size=50')).data as {
        results: { registration_no: string }[]
      }
    ).results
    let car = ''
    for (const c of cars.sort(() => Math.random() - 0.5).slice(0, 4)) {
      const before = await lastSms(page)
      const r = await app('POST', 'driver/onboard/vehicle/', {
        registration_no: c.registration_no,
      })
      if (r.status !== 204) continue
      const done = await app('POST', 'driver/onboard/vehicle/verify/', {
        code: await smsCode(page, before),
      })
      expect(done.status, JSON.stringify(done.data)).toBe(200)
      expect(done.data.status).toBe('APPROVED')
      car = c.registration_no
      break
    }
    expect(car, 'an e-rickshaw for this run').not.toBe('')

    // ---- 4) the officer's page
    await page.reload()
    await page.getByRole('button', { name: 'অনুমোদিত', exact: true }).click()
    await page.getByRole('row').filter({ hasText: licence }).getByRole('link').click()
    await expect(page.getByText(car)).toBeVisible()
    const act = async (name: string, reason: string) => {
      await page.getByRole('button', { name, exact: true }).click()
      const box = page.getByRole('dialog')
      await expect(box.getByRole('button', { name, exact: true })).toBeDisabled()
      await box.getByRole('textbox').fill(reason)
      await box.getByRole('button', { name, exact: true }).click()
      await expect(box).toHaveCount(0)
    }
    await act('স্থগিত করুন', 'ই২ই অভিযোগ')
    await expect(page.getByRole('button', { name: 'আবার চালু করুন' })).toBeVisible()
    expect((await app('GET', 'driver/status/')).data).toMatchObject({
      status: 'SUSPENDED',
      reason: 'ই২ই অভিযোগ',
    })
    await act('আবার চালু করুন', 'ই২ই মীমাংসা')
    await act('সম্মতি শেষ করুন', 'ই২ই অনুরোধ')
    await expect(page.getByText(/সম্মতি শেষ:/)).toBeVisible()

    // ---- 5) the account, by its mobile (in Bangla digits)
    await page.goto('/officer/ride/riders')
    const typed = mobile.replace(/\d/g, (d) => '০১২৩৪৫৬৭৮৯'[Number(d)] ?? d)
    await page.getByLabel('মোবাইল').fill(typed)
    await page.getByRole('button', { name: 'খুঁজুন', exact: true }).click()
    await expect(page.getByRole('row').filter({ hasText: mobile.slice(1) })).toHaveCount(1)
    expect(page.url()).not.toContain(mobile.slice(1))
    expect((await app('DELETE', 'me/')).status).toBe(204)
    expect((await app('GET', 'me/')).status).toBe(401)
  } finally {
    if (token) await app('DELETE', 'me/')
    for (const key of Object.keys(SETTINGS)) await put(page, key, was(key))
  }
})
