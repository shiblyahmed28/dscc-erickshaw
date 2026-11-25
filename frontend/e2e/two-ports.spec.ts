import { expect, test } from '@playwright/test'
import { CITIZEN_URL, OFFICER_URL } from './helpers'

// W1.3: the citizen and the officer portal are two origins; each sends a browser that opens the
// other's address to the right place, and both reach the same API.
test.use({ storageState: { cookies: [], origins: [] } })

test('each root opens its own portal', async ({ request }) => {
  const c = await request.get(`${CITIZEN_URL}/`, { maxRedirects: 0 })
  expect(c.headers()['location']).toMatch(/\/citizen\/$/)
  const o = await request.get(`${OFFICER_URL}/`, { maxRedirects: 0 })
  expect(o.headers()['location']).toMatch(/\/officer\/$/)
})

test('the officer app on the citizen port, and the citizen app on the officer port, redirect across', async ({
  request,
}) => {
  const a = await request.get(`${CITIZEN_URL}/officer/users`, { maxRedirects: 0 })
  expect(a.headers()['location']).toBe(`${OFFICER_URL}/officer/users`)
  const b = await request.get(`${OFFICER_URL}/citizen/home`, { maxRedirects: 0 })
  expect(b.headers()['location']).toBe(`${CITIZEN_URL}/citizen/home`)
  const q = await request.get(`${CITIZEN_URL}/q/abc123`, { maxRedirects: 0 })
  expect(q.headers()['location']).toBe(`${OFFICER_URL}/q/abc123`)
})

test('both origins serve the API', async ({ request }) => {
  for (const base of [CITIZEN_URL, OFFICER_URL]) {
    expect((await request.get(`${base}/api/v1/health/live/`)).ok()).toBe(true)
  }
})
