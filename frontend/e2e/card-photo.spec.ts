import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'
import { pdfText, portraitImages } from './pdf-images'

// X17: the printed registration card carries the owner's photo. The registrations are the demo
// ones (their owners' photos are invented faces); the card is made or fetched through the API with
// the signed-in officer's token and its PDF is read for the images it draws: the photo is a
// portrait-proportioned image next to the logo. The way from an uploaded photo to the card of a new
// registration is at the end of approvals.spec.ts.

type Status = {
  can_print: boolean
  has_photo: boolean
  last_print: { id: string } | null
}

test('the card of a registration whose owner has a photo prints the photo', async ({ page }) => {
  test.setTimeout(180_000)
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })

  const list = (await apiJson(page, 'GET', '/fleet/registrations/?page_size=40')).data as {
    results: Array<{ id: string; registration_no: string }>
  }
  // a card printed before X17 has no photo in it (the bug); the check looks for any registration
  // whose card does, preferring a new print (a registration without a card yet)
  let tried = 0
  let found = false
  for (const reg of list.results) {
    const status = (await apiJson(page, 'GET', `/fleet/registrations/${reg.id}/card-status/`))
      .data as Status
    if (!status.has_photo) continue
    let link = ''
    if (status.last_print) {
      const got = await apiJson(page, 'GET', `/fleet/registrations/${reg.id}/card-pdf/`)
      link = (got.data as { url: string }).url
    } else if (status.can_print) {
      const made = await apiJson(page, 'POST', `/fleet/registrations/${reg.id}/print-card/`)
      if (made.status !== 201) continue // e.g. no signatory set on this server
      link = (made.data as { url: string }).url
    }
    if (!link) continue
    tried += 1
    const bytes = await pdfText(page, link)
    expect(bytes.startsWith('%PDF-')).toBe(true)
    if (portraitImages(bytes) > 0) {
      found = true
      break
    }
  }
  test.skip(tried === 0, 'no registration with an owner photo and a printable card on this server')
  expect(found, 'a photo-proportioned image is on the card of one of the registrations').toBe(true)
})
