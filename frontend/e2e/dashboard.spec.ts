import { expect, test } from '@playwright/test'

// E12 (P5.2): the dashboard's numbers open the rows behind them. "Legally eligible" opens a drawer
// with vehicles and "View all" keeps the filters in the URL; "Revenue" opens the paid invoices
// (interim figure); a filter change survives a reload because it lives in the URL.

test('tiles drill down to rows, filters live in the URL', async ({ page }) => {
  test.setTimeout(120_000)
  await page.goto('/officer/')
  const tiles = page.getByRole('region', { name: 'মূল সংখ্যা' })
  await expect(tiles).toBeVisible({ timeout: 30_000 })
  await expect(page.getByRole('heading', { level: 2 })).toContainText('চলাচলের আইনগত যোগ্য')

  // Legally eligible -> drawer with vehicles -> view all, filters kept
  await page.getByLabel('সময়', { exact: true }).selectOption('30d')
  await expect(page).toHaveURL(/period=30d/)
  await tiles.getByRole('button', { name: /আইনত যোগ্য/ }).click()
  const drawer = page.getByRole('dialog')
  await expect(drawer.getByRole('table')).toBeVisible({ timeout: 20_000 })
  await expect(drawer.getByRole('link', { name: 'সব দেখুন' })).toHaveAttribute(
    'href',
    /\/dashboard\/list\/eligible\?period=30d/,
  )
  await drawer.getByRole('link', { name: 'সব দেখুন' }).click()
  await expect(page).toHaveURL(/\/officer\/dashboard\/list\/eligible\?period=30d/)
  await expect(page.getByRole('heading', { level: 2 })).toHaveText('আইনত যোগ্য')
  await expect(page.getByRole('table').first()).toBeVisible()

  // the URL carries the filters: a reload keeps them
  await page.reload()
  await expect(page.getByLabel('সময়', { exact: true })).toHaveValue('30d')

  // Revenue (interim) -> paid invoices
  await page.goto('/officer/?period=fy')
  await expect(tiles).toBeVisible({ timeout: 30_000 })
  await tiles.getByRole('button', { name: /রাজস্ব/ }).click()
  await expect(page.getByRole('dialog').getByRole('table')).toContainText('INV-', {
    timeout: 20_000,
  })
})
