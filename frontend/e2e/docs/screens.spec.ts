// DOC1: walks the shot list (shots.ts) once per language and saves the images, then the first
// pages of the generated documents as PDF files. Reads out/context.json (prepare.py).
import fs from 'node:fs'
import path from 'node:path'
import { expect, test, type Browser, type Locator, type Page } from '@playwright/test'
import {
  apiJson,
  CITIZEN_URL,
  KEYCLOAK_LOGIN,
  OFFICER_APP,
  OFFICER_URL,
  setServerPreferences,
} from '../helpers'
import { SHOTS, type Shot } from './shots'

type Lang = 'en' | 'bn'
interface Context {
  staff: Record<string, string>
  citizens: Record<string, string>
  apps: Record<string, string>
  [key: string]: unknown
}

const OUT = process.env.SHOTS_OUT ?? path.resolve('e2e/docs/out')
const PASSWORD = process.env.DEMO_STAFF_PASSWORD ?? ''
const LANGS = (process.env.SHOT_LANGS || 'en bn').split(/\s+/).filter(Boolean) as Lang[]
const ONLY = (process.env.SHOTS ?? '').split(/\s+/).filter(Boolean)
const NOT = (process.env.SHOT_NOT ?? '').split(/\s+/).filter(Boolean)
const wanted = (shot: Shot) =>
  !shot.skip && !NOT.includes(shot.id) && (ONLY.length === 0 || ONLY.includes(shot.id))

const context = (): Context =>
  JSON.parse(fs.readFileSync(path.join(OUT, 'context.json'), 'utf8')) as Context

function save(file: string, data: unknown): void {
  fs.mkdirSync(path.dirname(path.join(OUT, file)), { recursive: true })
  fs.writeFileSync(path.join(OUT, file), JSON.stringify(data, null, 2))
}
save('shots.json', SHOTS)

/** `{a.b}` from context.json. */
function fill(template: string): string {
  return template.replace(/\{([\w.]+)\}/g, (_, key: string) => {
    const value = key
      .split('.')
      .reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], context())
    if (typeof value !== 'string') throw new Error(`context.json has no ${key}`)
    return value
  })
}

/** The interface string `namespace:path.to.key` in one language (the app's own locale files). */
function tr(lang: Lang, key: string): string {
  const [ns, dotted = ''] = key.split(':')
  const file = path.resolve('src/locales', lang, `${ns}.json`)
  let node: unknown = JSON.parse(fs.readFileSync(file, 'utf8'))
  for (const part of dotted.split('.')) node = (node as Record<string, unknown>)[part]
  if (typeof node !== 'string') throw new Error(`no string ${key} (${lang})`)
  return node
}

// ------------------------------------------------------------------ signed-in pages

const sessions = new Map<string, Page>()
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true }
const DESKTOP = { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }

async function newPage(browser: Browser, lang: Lang, phone: boolean): Promise<Page> {
  const ctx = await browser.newContext({
    ...(phone ? PHONE : DESKTOP),
    locale: lang === 'bn' ? 'bn-BD' : 'en-GB',
    timezoneId: 'Asia/Dhaka',
    reducedMotion: 'reduce',
  })
  // the stored preference the language switch writes: the portals and the homepage
  await ctx.addInitScript((value) => {
    localStorage.setItem('dscc.lang', value)
    localStorage.setItem('dscc.home.lang', value)
  }, lang)
  return ctx.newPage()
}

/** Signs in on the Keycloak page; the password field is masked and never in a screenshot. */
async function signIn(page: Page, username: string, start: string, arrived: RegExp, lang: Lang) {
  expect(PASSWORD, 'DEMO_STAFF_PASSWORD must be set (stack.sh)').not.toBe('')
  await page.goto(start)
  await page.waitForURL(KEYCLOAK_LOGIN)
  await page.locator('input[name=username]').fill(username)
  await page.locator('input[name=password]').fill(PASSWORD)
  await page.locator('#kc-login').click()
  await page.waitForURL(arrived)
  await page.waitForFunction(() =>
    Object.keys(sessionStorage).some((k) => k.startsWith('oidc.user:')),
  )
  await setServerPreferences(page, {
    preferred_language: lang === 'bn' ? 'BN' : 'EN',
    preferred_theme: 'DSCC',
  })
}

async function sessionFor(browser: Browser, lang: Lang, shot: Shot): Promise<Page> {
  const role = shot.roles?.[lang] ?? shot.role
  const key = `${lang}|${role}|${shot.phone ? 'phone' : 'desk'}`
  const found = sessions.get(key)
  if (found) return found
  const page = await newPage(browser, lang, Boolean(shot.phone))
  const ctx = context()
  const staff = ctx.staff[role]
  const citizen = ctx.citizens[role]
  if (staff) await signIn(page, staff, `${OFFICER_URL}/officer/`, OFFICER_APP, lang)
  else if (citizen)
    await signIn(page, citizen, `${CITIZEN_URL}/citizen/home`, /\/citizen\/home/, lang)
  else expect(role, 'an unknown role in shots.ts').toBe('public')
  sessions.set(key, page)
  return page
}

// ------------------------------------------------------------------ the camera

/** Waits for the data: no request in flight, no spinner or skeleton, fonts in. */
async function settle(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle', { timeout: 20_000 }).catch(() => undefined)
  await expect(page.locator('[role=status] .animate-spin, .animate-pulse')).toHaveCount(0)
  await page.evaluate('document.fonts.ready.then(() => undefined)') // text: this file has no DOM types
  await page.waitForTimeout(800) // charts and map tiles paint after their data has arrived
}

// toasts closed, and the development server's query inspector (not part of a build) out of sight
const HIDDEN = '[data-sonner-toaster], .tsqd-open-btn-container, .tsqd-parent-container'

async function snap(page: Page, shot: Shot, lang: Lang): Promise<void> {
  await settle(page)
  const file = `${lang}/${shot.id}.jpg`
  const size = page.viewportSize() ?? DESKTOP.viewport
  if (shot.full) {
    // a window as tall as the page, so the side menu runs its full height beside it
    const height = await page.evaluate<number>('document.documentElement.scrollHeight')
    await page.setViewportSize({ width: size.width, height: Math.max(height, size.height) })
    await page.evaluate('window.scrollTo(0, 0)')
    await settle(page)
  }
  await page.screenshot({
    path: path.join(OUT, file),
    type: 'jpeg',
    quality: 85,
    animations: 'disabled',
    caret: 'hide',
    style: `${HIDDEN} { display: none !important }`,
  })
  if (shot.full) await page.setViewportSize(size)
  const url = new URL(page.url())
  save(`results/${lang}/${shot.id}.json`, {
    file,
    role: shot.roles?.[lang] ?? shot.role,
    // no query string and no tokens: only where the screen lives
    url: url.pathname.replace(/(\/q\/)[^/]+/, '$1…'),
  })
}

/** Brings a part of a long page to the middle of the window. */
async function show(target: Locator): Promise<void> {
  await expect(target).toBeVisible()
  await target.evaluate((el) => el.scrollIntoView({ block: 'center' }))
}

// ------------------------------------------------------------------ the steps of the screens

const main = (page: Page) => page.getByRole('main')

async function askAssistant(page: Page, lang: Lang, question: string): Promise<void> {
  const dialog = page.getByRole('dialog', { name: tr(lang, 'assistant:title') })
  await dialog.getByLabel(tr(lang, 'assistant:field')).fill(question)
  await dialog.getByRole('button', { name: tr(lang, 'assistant:send') }).click()
  await expect(dialog.getByRole('status')).toBeHidden()
  await settle(page)
}

/** A counter draft with its form fee paid, as the e2e counter flows make one. */
async function counterDraft(page: Page): Promise<string> {
  const made = await apiJson(page, 'POST', '/workflow/drafts/', {
    type: 'NEW',
    basic: { name_bn: 'আবু তাহের', name_en: 'ABU TAHER', mobile: '01300009001' },
  })
  expect(made.status, JSON.stringify(made.data)).toBe(201)
  const id = (made.data as { id: string }).id
  const sold = await apiJson(page, 'POST', `/workflow/drafts/${id}/sell/`, {
    method: 'COUNTER',
    receipt_no: `DOC-${Date.now()}`, // one paper receipt per form
  })
  expect(sold.status, JSON.stringify(sold.data)).toBe(200)
  return id
}

let filedCase = ''
type Step = (page: Page, lang: Lang, shot: Shot) => Promise<void>

const STEPS: Record<string, Step> = {
  'S-03b': async (page) => {
    await page.goto(`${CITIZEN_URL}/citizen/home`)
    await page.waitForURL(KEYCLOAK_LOGIN)
    await expect(page.locator('input[name=password]')).toHaveValue('')
  },
  'S-07': async (page) => {
    // the review page refuses before anything is submitted: its button stays off
    await page.goto(`${CITIZEN_URL}${fill('/citizen/apply/{apps.limitDraft}/declaration')}`)
    await settle(page)
    await show(main(page).getByRole('alert').first())
  },
  'S-11': async (page) => {
    await page.goto(`${CITIZEN_URL}/citizen/dues`)
    await settle(page)
    await main(page).locator('a[href$="/pay"]').first().click()
    await page.waitForURL(/\/citizen\/dues\/[0-9a-f-]+\/pay/)
  },
  'S-13': async (page, lang) => {
    await page.goto(`${CITIZEN_URL}/citizen/home`)
    await settle(page)
    await page.getByRole('button', { name: tr(lang, 'assistant:open') }).click()
    const bn = lang === 'bn'
    await askAssistant(page, lang, bn ? 'আমার আবেদনের অবস্থা কী' : 'What is my application status?')
    await askAssistant(
      page,
      lang,
      bn ? 'অন্যের তথ্য কেন দেখায় না' : 'Why no details of someone else?',
    )
  },
  'S-16': async (page, lang) => {
    await page.goto(`${OFFICER_URL}/officer/`)
    await settle(page)
    const id = await counterDraft(page)
    await page.goto(`${OFFICER_URL}/officer/applications/drafts/${id}/owner`)
    await settle(page)
    await main(page).getByLabel(tr(lang, 'person:nid.label')).fill(String(context().lookupNid))
    await main(page)
      .getByRole('button', { name: tr(lang, 'applications:person.check') })
      .click()
  },
  'S-17': async (page, lang) => {
    await page.goto(`${OFFICER_URL}${fill('/officer/applications/{apps.counterDue}')}`)
    await settle(page)
    const panel = page.getByRole('list', { name: tr(lang, 'finance:panel.title') })
    await panel
      .getByRole('button', { name: tr(lang, 'finance:panel.record') })
      .first()
      .click()
    await show(panel.getByRole('button', { name: tr(lang, 'finance:payOrder.submit') }).last())
  },
  'S-17b': async (page, lang) => {
    await page.goto(`${OFFICER_URL}${fill('/officer/applications/{apps.paid}')}`)
    await settle(page)
    const panel = page.getByRole('list', { name: tr(lang, 'finance:panel.title') })
    await panel
      .getByRole('button', { name: tr(lang, 'finance:panel.receipts'), exact: true })
      .first()
      .click()
    await show(panel.getByRole('button', { name: /RCP-/ }).first())
  },
  'S-18': async (page) => {
    // the officer's task, with the application, its documents and the decision
    await page.goto(`${OFFICER_URL}${fill('/officer/approvals/{verificationTask}')}`)
  },
  'S-19': async (page, lang) => {
    await settle(page)
    const items = page.locator('[data-testid^="item-"]')
    await expect(items.first()).toBeVisible()
    for (const item of await items.all()) {
      const pass = item.getByRole('button', { name: tr(lang, 'fitness:item.passBtn'), exact: true })
      if ((await pass.getAttribute('aria-pressed')) !== 'true') await pass.click()
      const box = item.getByRole('textbox').first()
      const id = await item.getAttribute('data-testid')
      if ((await box.count()) && !(await box.inputValue())) {
        await box.fill(id === 'item-HORN' ? '38' : '24')
        await box.blur()
      }
      await settle(page)
    }
    for (const box of await main(page).getByRole('checkbox').all()) {
      if (!(await box.isChecked())) {
        await box.click()
        await expect(box).toBeChecked()
      }
    }
    for (const part of await page.locator('[data-testid^="part-"]').all()) {
      const same = part.getByRole('button').first()
      if ((await same.getAttribute('aria-pressed')) !== 'true') await same.click()
      await expect(same).toHaveAttribute('aria-pressed', 'true')
    }
    await page.evaluate('window.scrollTo(0, 0)')
  },
  'S-20': async (page, lang) => {
    await page.getByRole('tab', { name: tr(lang, 'fitness:tab.countersign') }).click()
  },
  'S-23': async (page) => {
    await page.goto(`${OFFICER_URL}/officer/`)
    await settle(page)
    if (!filedCase) {
      const options = (await apiJson(page, 'GET', '/enforcement/cases/options/')).data as {
        offences: { offence_code: string }[]
        divisions: { id: string }[]
      }
      const filed = await apiJson(page, 'POST', '/enforcement/cases/', {
        subject_type: 'VEHICLE',
        subject_id: context().vehicle,
        police_division_id: options.divisions[0]?.id,
        place: 'গুলিস্তান মোড়',
        offence_code: options.offences[2]?.offence_code,
      })
      expect(filed.status, JSON.stringify(filed.data)).toBe(201)
      filedCase = (filed.data as { id: string }).id
    }
    await page.goto(`${OFFICER_URL}/officer/enforcement/${filedCase}`)
  },
  'S-26': async (page) => {
    // the numbers just entered, still drafts, each already holding a place of the quota
    await main(page).getByRole('combobox').first().selectOption('DRAFT')
  },
  'S-35': async (page) => {
    await page.goto(`${OFFICER_URL}/officer/admin/sms-log`)
  },
}
const URLS: Record<string, string> = { 'S-34': '/officer/admin/audit' }

function urlOf(shot: Shot): string | undefined {
  const url = URLS[shot.id] ?? shot.url
  if (!url) return undefined
  const base = shot.portal === 'officer' ? OFFICER_URL : CITIZEN_URL
  return `${base}${fill(url)}`
}

// ------------------------------------------------------------------ the run

for (const lang of LANGS) {
  test.describe(lang, () => {
    for (const shot of SHOTS.filter((s) => wanted(s) && s.portal !== 'documents')) {
      if (shot.portal === 'mobile') continue // mobile_shots.sh
      test(`${lang} ${shot.id} ${shot.title_en}`, async ({ browser }) => {
        fs.rmSync(path.join(OUT, `results/${lang}/${shot.id}.json`), { force: true })
        const page = await sessionFor(browser, lang, shot)
        try {
          const url = urlOf(shot)
          if (url) {
            await page.goto(url)
            await settle(page)
          }
          await STEPS[shot.id]?.(page, lang, shot)
          await snap(page, shot, lang)
        } catch (error) {
          save(`results/${lang}/${shot.id}.json`, {
            skipped: `failed: ${String((error as Error).message).split('\n')[0]}`,
          })
          await page.screenshot({ path: path.join(OUT, `failed/${lang}-${shot.id}.png`) })
          throw error
        }
      })
    }
  })
}

/** The API path of each document; `{x}` from context.json. */
const DOCUMENTS: Record<string, string> = {
  'D-01': '/fleet/registrations/{registration}/card-pdf/',
  'D-02': '/fleet/registrations/{registration}/blue-book-pdf/',
  'D-03': '/fleet/registrations/{registration}/plate-pdf/',
  'D-04': '/finance/receipts/{receipt}/pdf/',
  'D-05': '/licensing/licences/{licence}/pdf/',
  'D-06': '/licensing/checklist-runs/{checklistRun}/pdf/',
}

test.describe('documents', () => {
  for (const shot of SHOTS.filter((s) => wanted(s) && s.portal === 'documents')) {
    test(`${shot.id} ${shot.title_en}`, async ({ browser }) => {
      const file = path.join(OUT, `pdf/${shot.id}.pdf`)
      fs.rmSync(path.join(OUT, `results/pdf/${shot.id}.json`), { force: true })
      const page = await sessionFor(browser, 'en', shot)
      await page.goto(`${OFFICER_URL}/officer/`)
      await settle(page)
      const apiPath = fill(DOCUMENTS[shot.id] ?? '')
      // the answer is the PDF itself, or JSON with a download link
      const answer = await page.evaluate(async (p) => {
        const key = Object.keys(sessionStorage).find((k) => k.startsWith('oidc.user:'))
        const token = (
          JSON.parse(sessionStorage.getItem(key ?? '') ?? '{}') as { access_token?: string }
        ).access_token
        const res = await fetch(`/api/v1${p}`, { headers: { Authorization: `Bearer ${token}` } })
        if (!res.ok) return { status: res.status, url: '', b64: '', body: await res.text() }
        if (res.headers.get('content-type')?.includes('json'))
          return { status: res.status, url: ((await res.json()) as { url: string }).url, b64: '' }
        const bytes = new Uint8Array(await res.arrayBuffer())
        let text = ''
        for (const b of bytes) text += String.fromCharCode(b)
        return { status: res.status, url: '', b64: btoa(text) }
      }, apiPath)
      expect(answer.status, `${apiPath}: ${answer.body ?? ''}`).toBe(200)
      const pdf = answer.url
        ? Buffer.from(await (await fetch(answer.url)).arrayBuffer())
        : Buffer.from(answer.b64, 'base64')
      expect(pdf.subarray(0, 5).toString(), `${apiPath} is a PDF`).toBe('%PDF-')
      fs.mkdirSync(path.dirname(file), { recursive: true })
      fs.writeFileSync(file, pdf)
      save(`results/pdf/${shot.id}.json`, {
        file: `pdf/${shot.id}.png`,
        url: apiPath.replace(/[0-9a-f]{8}-[0-9a-f-]{27}/, '…'),
      })
    })
  }
})
