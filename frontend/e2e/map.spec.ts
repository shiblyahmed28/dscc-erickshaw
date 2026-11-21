import { expect, test } from '@playwright/test'

// E12 (P5.3): the map shows a badge per zone; a click opens its popup with a link to the zone
// dashboard. Layer choices survive a reload. Tiles may not load in the e2e container, so the test
// asserts on the badge, popup and navigation, not on the base map.

test('map badge opens a popup that leads to the zone dashboard; layer choices persist', async ({
  page,
}) => {
  test.setTimeout(120_000)
  await page.goto('/officer/map')
  const badge = page.locator('.dscc-badge [data-zone]').first()
  await expect(badge).toBeVisible({ timeout: 30_000 })
  const code = (await badge.getAttribute('data-zone')) ?? ''
  await badge.click()
  const link = page.getByRole('link', { name: 'অঞ্চল ড্যাশবোর্ড খুলুন' })
  await expect(link).toBeVisible()
  await expect(link).toHaveAttribute('href', new RegExp(`/zones/${code}$`))

  // layers: switch heat on, reload, it is still on; GPS stays disabled
  await page.getByRole('checkbox', { name: 'পর্যবেক্ষণের তাপচিত্র' }).check()
  await expect(page.getByRole('checkbox', { name: 'জিপিএস' })).toBeDisabled()
  await page.reload()
  await expect(page.getByRole('checkbox', { name: 'পর্যবেক্ষণের তাপচিত্র' })).toBeChecked({
    timeout: 30_000,
  })
  await page.getByRole('checkbox', { name: 'পর্যবেক্ষণের তাপচিত্র' }).uncheck()

  await page.locator('.dscc-badge [data-zone]').first().click()
  await page.getByRole('link', { name: 'অঞ্চল ড্যাশবোর্ড খুলুন' }).click()
  await expect(page).toHaveURL(new RegExp(`/officer/zones/${code}`))
})
