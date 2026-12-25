import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { NidLimitCard } from './NidLimitCard'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))
vi.mock('../lib/dates', async (orig) => ({
  ...(await orig<typeof import('../lib/dates')>()),
  todayDhaka: () => '2026-11-20',
}))

const PLAN = {
  plan: {
    kind: 'change',
    effective_from: '2026-11-20',
    effective_to: null,
    adjusts: [
      {
        id: 'r',
        effective_from: '2026-10-29',
        old_effective_to: null,
        new_effective_to: '2026-11-20',
      },
    ],
    deletes: null,
    back_dated: false,
    open_deadlines: [],
  },
  rule: null,
}

const row = (mode: string, from = '2026-10-29', next: unknown = null) => ({
  code: 'MAX_REG_PER_NID',
  description_bn: '',
  description_en: '',
  schema: {},
  version_count: 1,
  next,
  current: {
    id: 'r',
    code: 'MAX_REG_PER_NID',
    value: { limit: 5, mode },
    gazette_ref: 'Rule 4(8)',
    effective_from: from,
    effective_to: null,
    status: 'CURRENT',
    editable: false,
    description_bn: '',
    description_en: '',
  },
})
const calls = (method: string) => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === method)

function setup(data: unknown, perms = ['page.settings', 'settings.rules_manage']) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/core/rules/') return Promise.resolve([data])
    if (init?.method === 'POST') return Promise.resolve(PLAN)
    return Promise.resolve({})
  })
  return renderWithProviders(<NidLimitCard />)
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('NidLimitCard', () => {
  it('shows the limit, the mode and what the mode does', async () => {
    setup(row('WARN'))
    const card = await screen.findByRole('region', { name: 'প্রতি এনআইডিতে নিবন্ধন' })
    expect(within(card).getAllByText('সতর্কতা').length).toBeGreaterThan(0)
    expect(within(card).getByText('৫')).toBeInTheDocument()
    expect(
      within(card).getByText(/আবেদন গ্রহণ করা হয় এবং পর্যালোচকের জন্য চিহ্নিত/),
    ).toBeInTheDocument()
    expect(within(card).getByText(/২৯ অক্টোবর ২০২৬ থেকে কার্যকর/)).toBeInTheDocument()
  })

  it('explains BLOCK and offers the switch back', async () => {
    setup(row('BLOCK'))
    expect(await screen.findByText(/সীমা পূর্ণ হলে আবেদন জমা দেওয়া যায় না/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /পদ্ধতি “সতর্কতা” করুন/ })).toBeInTheDocument()
  })

  it('needs a reference and a typed reason, shows the plan, and posts the new version', async () => {
    setup(row('WARN'))
    await userEvent.click(await screen.findByRole('button', { name: /পদ্ধতি “বাধা” করুন/ }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByLabelText('কার্যকর হবে')).toHaveValue('2026-11-20') // today is allowed
    await userEvent.click(within(dialog).getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    expect(within(dialog).getByText('কারণ লিখুন')).toBeInTheDocument() // no reason, no request
    expect(calls('POST')).toHaveLength(0)
    await userEvent.type(within(dialog).getByLabelText('গেজেট / অনুমোদনের সূত্র'), 'Policy 3/2026')
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'Policy decision')
    await userEvent.click(within(dialog).getByRole('button', { name: 'পরিবর্তন যাচাই করুন' }))
    await within(dialog).findByRole('region', { name: 'কী বদলাবে' })
    expect(calls('POST')[0]?.[0]).toBe('/core/rules/MAX_REG_PER_NID/versions/?dry_run=true')
    expect(calls('POST')).toHaveLength(1) // only the dry run so far
    await userEvent.click(within(dialog).getByRole('button', { name: 'নিশ্চিত করে সংরক্ষণ' }))
    await waitFor(() => expect(calls('POST')).toHaveLength(2))
    expect(calls('POST')[1]).toEqual([
      '/core/rules/MAX_REG_PER_NID/versions/',
      {
        method: 'POST',
        body: {
          value: { limit: 5, mode: 'BLOCK' },
          effective_from: '2026-11-20',
          gazette_ref: 'Policy 3/2026',
          reason: 'Policy decision',
        },
      },
    ])
  })

  it('a version that started today can only be changed from tomorrow', async () => {
    setup(row('BLOCK', '2026-11-20'))
    expect(await screen.findByText(/আগামীকাল থেকে শুরু হতে পারে/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /পদ্ধতি “সতর্কতা” করুন/ }))
    expect(await screen.findByLabelText('কার্যকর হবে')).toHaveValue('2026-11-21')
  })

  it('shows a scheduled change', async () => {
    setup(row('WARN', '2026-10-29', { ...row('BLOCK', '2026-12-01').current }))
    expect(await screen.findByText(/নির্ধারিত: ১ ডিসেম্বর ২০২৬ থেকে বাধা/)).toBeInTheDocument()
  })

  it('has no switch without rules_manage', async () => {
    setup(row('WARN'), ['page.settings'])
    await screen.findByRole('region', { name: 'প্রতি এনআইডিতে নিবন্ধন' })
    expect(screen.queryByRole('button', { name: /বদলান/ })).toBeNull()
  })
})
