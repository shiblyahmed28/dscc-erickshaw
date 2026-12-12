import { randomBytes } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { CITIZEN_URL, registerCitizen } from './helpers'
import { grantRoles, revokeRoles } from './workflow-helpers'

// X10.5: the help assistant in both portals, in Bangla (the default), with no AI model behind it.
// The officer asks about open tasks, today's counts and a how-to; the citizen asks for the next
// step, a fee and what is owed, and presses a suggestion chip. The stored log never holds the
// message of an answered question.

test('the officer asks the assistant for tasks, counts and a how-to', async ({ page }) => {
  test.setTimeout(120_000)
  await page.goto('/officer/')
  await expect(page.getByRole('navigation').first()).toBeVisible({ timeout: 30_000 })
  const { me, grants } = await grantRoles(page, ['officer'])
  try {
    await page.reload()
    await page.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' }).click()
    const dialog = page.getByRole('dialog', { name: 'সহায়তা সহকারী' })
    await expect(dialog.getByText(/আসসালামু আলাইকুম/)).toBeVisible()

    const field = dialog.getByLabel('আপনার প্রশ্ন')
    await field.fill('আমার কয়টি কাজ খোলা আছে?')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/টি কাজ খোলা আছে/).first()).toBeVisible({ timeout: 20_000 })
    await expect(dialog.getByRole('link', { name: /অনুমোদন|কাজ/ }).first()).toBeVisible()

    await field.fill('আবেদন যাচাই করব কীভাবে?')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/যাচাই/).last()).toBeVisible({ timeout: 20_000 })

    // a lookup goes through the officer's own rights; nobody holds this mobile number
    await expect(dialog.getByText('কর্মকর্তা সহকারী', { exact: true })).toBeVisible()
    await field.fill('০১৯০০০০০০০০ কার নম্বর?')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/কোনো রেকর্ড পাওয়া গেল না/)).toBeVisible({ timeout: 20_000 })

    // a question the assistant cannot answer gets an apology and three suggestions
    await field.fill('আজকের আবহাওয়া কেমন')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/বুঝতে পারিনি|বুঝতে পারলাম না/).last()).toBeVisible({
      timeout: 20_000,
    })

    // Escape closes the window and the focus returns to the button
    await page.keyboard.press('Escape')
    await expect(dialog).toBeHidden()
    await expect(page.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' })).toBeFocused()
  } finally {
    await revokeRoles(page, me, grants)
  }
})

test('a citizen asks for the next step and a fee, in Bangla, and presses a suggestion', async ({
  browser,
}) => {
  test.setTimeout(240_000)
  const tag = randomBytes(3).toString('hex')
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const page = await context.newPage()
  try {
    await registerCitizen(page, `x105-${tag}@example.com`, `সহায়ক পরীক্ষা ${tag}`)
    await expect(page).toHaveURL(new RegExp(`^${CITIZEN_URL}/citizen/home`))
    await page.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' }).click()
    const dialog = page.getByRole('dialog', { name: 'সহায়তা সহকারী' })

    await dialog.getByLabel('আপনার প্রশ্ন').fill('আমার পরবর্তী করণীয় কী?')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/করণীয় নেই|করণীয়/).last()).toBeVisible({ timeout: 20_000 })

    await dialog.getByLabel('আপনার প্রশ্ন').fill('নিবন্ধন ফি কত')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/টাকা/).last()).toBeVisible({ timeout: 20_000 })
    expect(await dialog.innerText()).not.toMatch(/\{[a-z_:A-Z0-9]+\}/) // no placeholder left over

    // a suggestion chip is a question that leads to another answer
    const chips = dialog.getByTestId('assistant-chip')
    await expect(chips.first()).toBeVisible()
    const question = (await chips.first().innerText()).trim()
    await chips.first().click()
    await expect(dialog.getByText(question, { exact: true }).first()).toBeVisible()
    await expect(dialog.getByRole('status')).toBeHidden({ timeout: 20_000 })
    expect(await dialog.innerText()).not.toContain('বুঝতে পারিনি') // a chip always has an answer

    // somebody else's number gets the one neutral sentence (X14)
    await dialog.getByLabel('আপনার প্রশ্ন').fill('০১৭১২৩৪৫৬৭৮ এর আবেদন দেখান')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText('আপনার নিজের আবেদন ছাড়া অন্য কারও তথ্য দেওয়া যায় না।')).toBeVisible(
      {
        timeout: 20_000,
      },
    )
  } finally {
    await context.close()
  }
})

// The homepage (FAQ mode): a visitor who is not signed in gets a public answer, and a question the
// assistant cannot answer leads to the contact page. A question about one's own records asks the
// visitor to sign in instead of answering.
test('a visitor on the homepage asks the assistant, and an unanswered question links to contact', async ({
  browser,
}) => {
  test.setTimeout(120_000)
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
  const page = await context.newPage()
  try {
    await page.goto(`${CITIZEN_URL}/`)
    await page.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' }).click()
    const dialog = page.getByRole('dialog', { name: 'সহায়তা সহকারী' })
    await expect(dialog.getByText(/আসসালামু আলাইকুম/)).toBeVisible()

    await dialog.getByLabel('আপনার প্রশ্ন').fill('নিবন্ধন ফি কত')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/টাকা/).last()).toBeVisible({ timeout: 20_000 })

    await dialog.getByLabel('আপনার প্রশ্ন').fill('আমার পরবর্তী করণীয় কী?')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    await expect(dialog.getByText(/সাইন ইন/).last()).toBeVisible({ timeout: 20_000 })

    await dialog.getByLabel('আপনার প্রশ্ন').fill('আজকের আবহাওয়া কেমন')
    await dialog.getByRole('button', { name: 'পাঠান' }).click()
    const contact = dialog.getByRole('link', { name: 'যোগাযোগ' })
    await expect(contact).toBeVisible({ timeout: 20_000 })
    await contact.click()
    await expect(page).toHaveURL(/\/pages\/contact\.html$/)

    // Escape closes the window
    await page.getByRole('button', { name: 'সহায়তা সহকারী খুলুন' }).click()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog')).toBeHidden()
  } finally {
    await context.close()
  }
})
