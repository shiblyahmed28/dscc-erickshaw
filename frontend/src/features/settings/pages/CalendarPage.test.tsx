import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/shared/api/errors'
import { renderWithProviders } from '@/test/utils'
import CalendarPage from './CalendarPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  uploadFile: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))
vi.mock('@/shared/files/upload', () => ({ uploadFile: mocks.uploadFile }))
vi.mock('../lib/dates', async (orig) => ({
  ...(await orig<typeof import('../lib/dates')>()),
  todayDhaka: () => '2026-11-20',
}))

const YEAR = {
  year: 2026,
  today: '2026-11-20',
  weekend_days: [4, 5],
  exceptions: [
    {
      date: '2026-12-16',
      is_working_day: false,
      note_bn: 'বিজয় দিবস',
      note_en: 'Victory Day',
      past: false,
    },
    { date: '2026-12-18', is_working_day: true, note_bn: '', note_en: 'Special', past: false },
  ],
}
const puts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'PUT')
const deletes = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'DELETE')
const day = (iso: string) =>
  document.querySelector(`button[data-date="${iso}"]`) as HTMLButtonElement

function setup(opts: { super?: boolean; perms?: string[] } = {}) {
  const perms = opts.perms ?? ['page.settings', 'settings.rules_manage']
  mocks.me = {
    data: {
      permissions: perms,
      scopes: {},
      all_scope_codes: perms,
      is_super_admin: opts.super === true,
    },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.startsWith('/core/calendar/?year=')) return Promise.resolve(YEAR)
    if (url.startsWith('/core/calendar/working-days/'))
      return Promise.resolve({ from: '2026-12-01', n: 30, result: '2027-01-13' })
    return Promise.resolve({ date: '2026-12-01', is_working_day: false, exception: null })
  })
  return renderWithProviders(<CalendarPage />)
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.uploadFile.mockReset()
})

describe('CalendarPage', () => {
  it('draws twelve months with weekends, holidays and special working days marked', async () => {
    setup()
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    expect(screen.getAllByRole('region', { name: /২০২৬/ })).toHaveLength(12)
    expect(day('2026-12-16').dataset.state).toBe('holiday')
    expect(day('2026-12-18').dataset.state).toBe('special') // a Friday worked on purpose
    expect(day('2026-12-19').dataset.state).toBe('weekend') // Saturday
    expect(day('2026-12-20').dataset.state).toBe('normal') // Sunday
    expect(day('2026-12-16').title).toBe('বিজয় দিবস')
  })

  it('locks past dates for a normal admin but lets a super admin open them', async () => {
    const { unmount } = setup()
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    expect(day('2026-11-19')).toBeDisabled()
    expect(day('2026-11-20')).toBeEnabled() // today is not the past
    unmount()
    setup({ super: true })
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    expect(day('2026-11-19')).toBeEnabled()
  })

  it('marks a future date as a holiday: reason is required, then it is saved', async () => {
    setup()
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(day('2026-12-21')) // a Monday
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/সাধারণ সপ্তাহের নিয়ম: কর্মদিবস/)).toBeInTheDocument()
    await userEvent.click(within(dialog).getByLabelText('এটি কর্মদিবস')) // uncheck: a holiday
    await userEvent.type(within(dialog).getByLabelText('টীকা (ইংরেজি)'), 'Test holiday')
    expect(within(dialog).getByRole('button', { name: 'সংরক্ষণ' })).toBeDisabled() // no reason yet
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'Notification 5')
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    await waitFor(() => expect(puts()).toHaveLength(1))
    expect(puts()[0]).toEqual([
      '/core/calendar/2026-12-21/',
      {
        method: 'PUT',
        body: {
          is_working_day: false,
          note_bn: '',
          note_en: 'Test holiday',
          reason: 'Notification 5',
        },
      },
    ])
  })

  it('an existing exception can go back to the normal week rule', async () => {
    setup()
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(day('2026-12-16'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByLabelText('টীকা (ইংরেজি)')).toHaveValue('Victory Day')
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'Cancelled')
    await userEvent.click(within(dialog).getByRole('button', { name: 'সাধারণ সপ্তাহের নিয়মে ফিরুন' }))
    await waitFor(() => expect(deletes()).toHaveLength(1))
    expect(deletes()[0]).toEqual([
      '/core/calendar/2026-12-16/',
      { method: 'DELETE', body: { reason: 'Cancelled' } },
    ])
  })

  it('a past date opened by a super admin explains the rule and still needs a reason', async () => {
    setup({ super: true })
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(day('2026-11-19'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/শুধু সুপার অ্যাডমিন কারণসহ বদলাতে পারেন/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'সংরক্ষণ' })).toBeDisabled()
  })

  it('shows the server refusal inside the dialog', async () => {
    setup()
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === 'PUT')
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'CALENDAR_PAST_LOCKED',
            messageBn: 'অতীত তারিখ বদলানো যায় না।',
            messageEn: 'locked',
          }),
        )
      return Promise.resolve(YEAR)
    })
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(day('2026-12-22'))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByLabelText('এটি কর্মদিবস'))
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'x')
    await userEvent.click(within(dialog).getByRole('button', { name: 'সংরক্ষণ' }))
    expect(await within(dialog).findByText('অতীত তারিখ বদলানো যায় না।')).toBeInTheDocument()
  })

  it('without rules_manage the dialog is read-only', async () => {
    setup({ perms: ['page.settings'] })
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    expect(screen.queryByRole('button', { name: 'সিএসভি আমদানি…' })).toBeNull()
    await userEvent.click(day('2026-12-21'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).queryByRole('button', { name: 'সংরক্ষণ' })).toBeNull()
    expect(within(dialog).getByLabelText('এটি কর্মদিবস')).toBeDisabled()
  })

  it('counts working days with the server helper', async () => {
    setup()
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(screen.getByRole('button', { name: 'গণনা করুন' }))
    expect(await screen.findByRole('status')).toHaveTextContent(
      '৩০ কর্মদিবস পরে হলো ১৩ জানুয়ারি ২০২৭',
    )
    expect(mocks.apiFetch).toHaveBeenCalledWith('/core/calendar/working-days/?from=2026-11-20&n=30')
  })
})

describe('CSV import wizard', () => {
  const REPORT = (errors: number) => ({
    errors,
    committed: false,
    counts: { create: 1, update: 0, remove: 0, unchanged: 0 },
    rows: [
      {
        line: 2,
        date: '2026-12-21',
        is_working_day: false,
        note_bn: '',
        note_en: '',
        status: 'ok',
        action: 'create',
        errors: [],
      },
      ...(errors
        ? [
            {
              line: 3,
              date: 'bad',
              is_working_day: null,
              note_bn: '',
              note_en: '',
              status: 'error',
              action: '',
              errors: ['date_invalid'],
            },
          ]
        : []),
    ],
  })

  async function openWizard(report: unknown) {
    setup()
    mocks.uploadFile.mockResolvedValue({ id: 'file-1' })
    mocks.apiFetch.mockImplementation(
      (url: string, init?: { method?: string; body?: { commit?: boolean } }) => {
        if (url === '/core/calendar/import/')
          return Promise.resolve(
            init?.body?.commit ? { ...(report as object), committed: true } : report,
          )
        return Promise.resolve(YEAR)
      },
    )
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(screen.getByRole('button', { name: 'সিএসভি আমদানি…' }))
    const dialog = await screen.findByRole('dialog')
    const file = new File(['date,is_working_day,note_bn,note_en\n'], 'h.csv', { type: 'text/csv' })
    await userEvent.upload(within(dialog).getByLabelText('সিএসভি ফাইল বাছাই করুন'), file)
    return dialog
  }
  const imports = () => mocks.apiFetch.mock.calls.filter((c) => c[0] === '/core/calendar/import/')

  it('uploads as an IMPORT file, previews, and shows the problems line by line', async () => {
    const dialog = await openWizard(REPORT(1))
    expect(await within(dialog).findByText(/১টি নতুন/)).toBeInTheDocument()
    expect(mocks.uploadFile).toHaveBeenCalledWith(expect.objectContaining({ purpose: 'IMPORT' }))
    expect(within(dialog).getByText('তারিখ নয় (YYYY-MM-DD লিখুন)')).toBeInTheDocument()
    expect(within(dialog).getByRole('alert')).toHaveTextContent('১টি লাইনে ভুল আছে')
    expect(within(dialog).getByRole('button', { name: 'আমদানি করুন' })).toBeDisabled() // nothing imports with an error
    expect(within(dialog).queryByLabelText('আমদানির কারণ')).toBeNull()
    expect(imports().map((c) => c[1].body.commit)).toEqual([false])
  })

  it('a clean file needs a reason, then commits', async () => {
    const dialog = await openWizard(REPORT(0))
    const commit = within(dialog).getByRole('button', { name: 'আমদানি করুন' })
    await within(dialog).findByLabelText('আমদানির কারণ')
    expect(commit).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('আমদানির কারণ'), 'Yearly list')
    await userEvent.click(commit)
    await waitFor(() => expect(imports()).toHaveLength(2))
    expect(imports()[1]?.[1].body).toEqual({
      file_id: 'file-1',
      commit: true,
      reason: 'Yearly list',
    })
  })

  it('explains a file with the wrong columns', async () => {
    setup()
    mocks.uploadFile.mockResolvedValue({ id: 'file-2' })
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url === '/core/calendar/import/')
        return Promise.reject(
          new ApiError({
            status: 422,
            type: 'business_rule',
            code: 'CSV_INVALID',
            messageBn: 'ফাইল সঠিক নয়',
            messageEn: 'bad',
          }),
        )
      return Promise.resolve(YEAR)
    })
    await screen.findByRole('region', { name: /ডিসেম্বর/ })
    await userEvent.click(screen.getByRole('button', { name: 'সিএসভি আমদানি…' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.upload(
      within(dialog).getByLabelText('সিএসভি ফাইল বাছাই করুন'),
      new File(['x'], 'bad.csv', { type: 'text/csv' }),
    )
    expect(await within(dialog).findByText(/কলাম ঠিক এই ক্রমে হতে হবে/)).toBeInTheDocument()
  })
})
