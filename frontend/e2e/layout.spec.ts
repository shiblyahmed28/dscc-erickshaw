import { expect, test } from '@playwright/test'
import { deleteKeycloakUser, findKeycloakUserId, registerCitizen } from './helpers'

// X18 T9 (B-018): the longest form dialog (add a manufacturer) must fit a laptop window and scroll,
// so the Close and Save buttons stay reachable. Found by hand in Chrome on the QA stack.

test('the add-manufacturer dialog fits a small window and its Save button can be reached', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 640 })
  await page.goto('/officer/settings/fleet')
  await page.getByRole('button', { name: /add manufacturer|প্রস্তুতকারক যোগ করুন/i }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  const box = await dialog.boundingBox()
  expect(box, 'the dialog has a box').not.toBeNull()
  expect(box!.y).toBeGreaterThanOrEqual(0)
  expect(box!.y + box!.height).toBeLessThanOrEqual(640)
  const save = dialog.getByRole('button', { name: /save|সংরক্ষণ/i })
  await save.scrollIntoViewIfNeeded()
  await expect(save).toBeInViewport()
})

// B-043: at phone width the classic header's title shrank to two letters beside the buttons.
test('the page title stays readable on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 740 })
  await page.goto('/officer/vehicles')
  const title = page.locator('header h1')
  await expect(title).toBeVisible()
  expect((await title.boundingBox())!.width).toBeGreaterThan(300)
})

test.describe('a citizen', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test('sees the portal title uncovered on a phone', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 740 })
    const email = `layout.${Date.now().toString(36)}@example.com`
    await registerCitizen(page, email, 'পরীক্ষা নাগরিক')
    try {
      const title = page.locator('header h1')
      await expect(title).toBeVisible({ timeout: 30_000 })
      expect((await title.boundingBox())!.width).toBeGreaterThan(250)
    } finally {
      await deleteKeycloakUser(await findKeycloakUserId(email))
    }
  })
})
