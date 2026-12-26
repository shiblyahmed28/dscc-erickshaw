import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { S3_ORIGIN } from './helpers'

// Signed in as the e2e officer through the Keycloak SSO cookies written by global-setup.
const pdfBytes = () => Buffer.from(`%PDF-1.7\n${'e2e '.repeat(120)}\n%%EOF`)

test('upload a PDF on the dev page, open the presigned link, find the event in the audit log', async ({
  page,
}) => {
  const name = `e2e-upload-${randomBytes(4).toString('hex')}.pdf`
  await page.goto('/officer/dev/upload')
  await expect(page.getByRole('heading', { name: /ফাইল আপলোড/ })).toBeVisible()

  await page
    .locator('input[type=file]')
    .setInputFiles({ name, mimeType: 'application/pdf', buffer: pdfBytes() })
  await expect(page.getByText('আপলোড সম্পন্ন')).toBeVisible()
  await expect(page.getByText(name)).toBeVisible()
  const hash = (await page.getByText(/এসএইচএ-২৫৬:/).innerText()).split(':')[1]?.trim() ?? ''
  expect(hash).toMatch(/^[0-9a-f]{8}$/)

  // the download link: MinIO answers on the public endpoint with the stored PDF
  await page.getByRole('button', { name: 'ফাইল খুলুন' }).click()
  const link = page.getByRole('link', { name: 'ফাইল খুলুন' })
  await expect(link).toBeVisible()
  const href = (await link.getAttribute('href')) ?? ''
  expect(new URL(href).origin).toBe(S3_ORIGIN)
  expect(new URL(href).searchParams.get('X-Amz-Expires')).toBe('300') // valid for 5 minutes
  const download = await fetch(href)
  expect(download.status).toBe(200)
  expect((await download.text()).startsWith('%PDF-1.7')).toBe(true)

  // the audit log has the upload, without the file name, with the hash
  await page.getByRole('link', { name: 'অডিট লগ দেখুন' }).click()
  await page.getByLabel('বিষয় (যেমন core.file)').fill('core.file')
  await page.getByLabel('ব্যবহারকারী (ইমেইল)').fill('e2e.officer')
  await page.getByRole('button', { name: 'খুঁজুন' }).click()
  const first = page.getByRole('table', { name: 'অডিট লগ' }).getByRole('row').nth(1)
  await expect(first).toContainText('e2e.officer@dscc.local')
  await expect(first).toContainText('তৈরি')
  await first.click()
  const sheet = page.getByRole('dialog')
  await expect(sheet.getByText('sha256')).toBeVisible()
  await expect(sheet.getByText(new RegExp(`^${hash}`))).toBeVisible()
  await expect(sheet.getByText('purpose')).toBeVisible()
  await expect(sheet).not.toContainText(name) // file names never reach the audit log
})

test('a disguised .exe named .pdf is refused with the Bangla and English message', async ({
  page,
}) => {
  await page.goto('/officer/dev/upload')
  const exe = Buffer.concat([Buffer.from('MZ\x90\x00\x03\x00\x00\x00'), Buffer.alloc(400)])
  await page
    .locator('input[type=file]')
    .setInputFiles({ name: 'invoice.pdf', mimeType: 'application/pdf', buffer: exe })
  await expect(page.getByRole('alert')).toContainText('আপলোড করা যায়নি')
  await expect(page.getByRole('alert')).toContainText('এই ধরনের ফাইল গ্রহণযোগ্য নয়')

  await page.getByRole('radio', { name: 'EN' }).click()
  await page
    .locator('input[type=file]')
    .setInputFiles({ name: 'invoice2.pdf', mimeType: 'application/pdf', buffer: exe })
  await expect(page.getByRole('alert')).toContainText('This file type is not allowed')
  // leave the preference as it was, and saved: the next test starts with what the server has
  const saved = page.waitForResponse(
    (r) =>
      r.url().includes('/iam/me/preferences/') &&
      r.request().method() === 'PATCH' &&
      (r.request().postData() ?? '').includes('"BN"'),
  )
  await page.getByRole('radio', { name: 'বাং' }).click()
  await saved
})

test('the browser rejects a wrong type and an oversize file before any request', async ({
  page,
}) => {
  await page.goto('/officer/dev/upload')
  let uploads = 0
  page.on('request', (r) => {
    if (r.url().includes('/api/v1/core/files/') && r.method() === 'POST') uploads++
  })
  await page.locator('input[type=file]').setInputFiles({
    name: 'virus.exe',
    mimeType: 'application/x-msdownload',
    buffer: Buffer.from('x'),
  })
  await expect(page.getByRole('alert')).toContainText('এই ধরনের ফাইল গ্রহণযোগ্য নয়')
  await page.locator('input[type=file]').setInputFiles({
    name: 'big.pdf',
    mimeType: 'application/pdf',
    buffer: Buffer.alloc(6 * 1024 * 1024, 1),
  })
  await expect(page.getByRole('alert')).toContainText('অনেক বড়')
  expect(uploads).toBe(0)
})
