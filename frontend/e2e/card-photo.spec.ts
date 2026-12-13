import { expect, test } from '@playwright/test'
import { apiJson } from './helpers'

// X17: the printed registration card carries the owner's photo. The registrations are the demo
// ones (their owners' photos are invented faces); the card is made or fetched through the API with
// the signed-in officer's token and its PDF is read for the images it draws: the photo is a
// portrait-proportioned image next to the logo.

type Status = {
  can_print: boolean
  has_photo: boolean
  last_print: { id: string } | null
}

/** Width and height of every image XObject in the PDF (their dictionaries are not compressed). */
function imageSizes(pdf: string): Array<[number, number]> {
  const sizes: Array<[number, number]> = []
  for (const dict of pdf.match(/<<[^<>]*\/Subtype\s*\/Image[^<>]*>>/g) ?? []) {
    const w = /\/Width\s+(\d+)/.exec(dict)
    const h = /\/Height\s+(\d+)/.exec(dict)
    if (w && h) sizes.push([Number(w[1]), Number(h[1])])
  }
  return sizes
}

test('the card of a registration whose owner has a photo prints the photo', async ({ page }) => {
  test.setTimeout(180_000)
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })

  const list = (await apiJson(page, 'GET', '/fleet/registrations/?page_size=40')).data as {
    results: Array<{ id: string; registration_no: string }>
  }
  let link = ''
  for (const reg of list.results) {
    const status = (await apiJson(page, 'GET', `/fleet/registrations/${reg.id}/card-status/`))
      .data as Status
    if (!status.has_photo) continue
    if (status.last_print) {
      const got = await apiJson(page, 'GET', `/fleet/registrations/${reg.id}/card-pdf/`)
      link = (got.data as { url: string }).url
    } else if (status.can_print) {
      const made = await apiJson(page, 'POST', `/fleet/registrations/${reg.id}/print-card/`)
      if (made.status !== 201) continue // e.g. no signatory set on this server
      link = (made.data as { url: string }).url
    }
    if (link) break
  }
  test.skip(!link, 'no registration with an owner photo and a printable card on this server')

  const bytes = await page.evaluate(async (url) => {
    const res = await fetch(url)
    const buffer = new Uint8Array(await res.arrayBuffer())
    let text = ''
    for (const b of buffer) text += String.fromCharCode(b)
    return text
  }, link)
  expect(bytes.startsWith('%PDF-')).toBe(true)
  const portraits = imageSizes(bytes).filter(([w, h]) => w / h > 0.7 && w / h < 0.9)
  expect(portraits.length, 'a photo-proportioned image is on the card').toBeGreaterThan(0)
})
