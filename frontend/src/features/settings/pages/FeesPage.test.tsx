import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/shared/i18n'
import { renderWithProviders } from '@/test/utils'
import FeesPage from './FeesPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const version = (code: string, amount: string, over = {}) => ({
  id: `${code}-1`,
  code,
  name_bn: 'নিবন্ধন ফি',
  name_en: 'Registration fee',
  amount,
  passenger_capacity: code.endsWith('2P') ? 2 : null,
  gazette_ref: 'S.R.O. 384-Law/2026, Schedule II',
  is_active: true,
  note_bn: '',
  note_en: '',
  effective_from: '2026-10-29',
  effective_to: null,
  status: 'CURRENT',
  editable: false,
  ...over,
})
const FEES = [
  {
    code: 'FORM',
    name_bn: 'আবেদন ফরম ফি',
    name_en: 'Application form fee',
    passenger_capacity: null,
    pending: false,
    version_count: 1,
    next: null,
    current: version('FORM', '100.00', { effective_from: '2026-11-03' }),
  },
  {
    code: 'REG_2P',
    name_bn: 'নিবন্ধন ফি (দুই যাত্রী)',
    name_en: 'Registration fee (2 passengers)',
    passenger_capacity: 2,
    pending: false,
    version_count: 2,
    current: version('REG_2P', '8000.00'),
    next: version('REG_2P', '9000.00', {
      id: 'next',
      effective_from: '2026-12-21',
      status: 'FUTURE',
      editable: true,
    }),
  },
  {
    code: 'REG_4P',
    name_bn: 'নিবন্ধন ফি (চার যাত্রী)',
    name_en: 'Registration fee (4 passengers)',
    passenger_capacity: 4,
    pending: false,
    version_count: 1,
    next: null,
    current: version('REG_4P', '10000.00'),
  },
  {
    code: 'DUP_PLATE',
    name_bn: 'ডুপ্লিকেট নম্বর প্লেট ফি',
    name_en: 'Duplicate plate fee',
    passenger_capacity: null,
    pending: true,
    version_count: 1,
    next: null,
    current: version('DUP_PLATE', '0.00', {
      is_active: false,
      note_bn: 'অপেক্ষায়',
      note_en: 'Pending',
    }),
  },
]
const HISTORY = [FEES[1]!.current, FEES[1]!.next]

function setup(perms = ['page.settings', 'settings.fees_manage']) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url === '/finance/fee-types/') return Promise.resolve(FEES)
    if (url === '/finance/fee-types/REG_2P/versions/') return Promise.resolve(HISTORY)
    return Promise.resolve([])
  })
  return renderWithProviders(<FeesPage />)
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('FeesPage', () => {
  it('groups the fees and writes amounts in Bangla digits with the taka sign', async () => {
    setup()
    await screen.findByRole('table', { name: 'নিবন্ধন' })
    const reg = within(screen.getByRole('table', { name: 'নিবন্ধন' }))
    expect(reg.getByText('৳ ৮,০০০')).toBeInTheDocument()
    expect(reg.getByText('৳ ১০,০০০')).toBeInTheDocument()
    expect(
      within(screen.getByRole('table', { name: 'আবেদন' })).getByText('৳ ১০০'),
    ).toBeInTheDocument()
    expect(reg.getByText('২১ ডিসেম্বর ২০২৬ থেকে: ৳ ৯,০০০')).toBeInTheDocument()
  })

  it('formats amounts in English too', async () => {
    await i18n.changeLanguage('en')
    setup()
    await screen.findByRole('table', { name: 'Registration' })
    expect(
      within(screen.getByRole('table', { name: 'Registration' })).getByText('৳ 8,000'),
    ).toBeInTheDocument()
    expect(
      within(screen.getByRole('table', { name: 'Registration' })).getByText(
        'from 21 Dec 2026: ৳ 9,000',
      ),
    ).toBeInTheDocument()
  })

  it('marks the undecided fees as pending DSCC decision', async () => {
    setup()
    const other = within(await screen.findByRole('table', { name: 'অন্যান্য' }))
    expect(other.getByText('নির্ধারণ বাকি (ডিএসসিসি)')).toBeInTheDocument()
    await userEvent.click(other.getByText(/ডুপ্লিকেট নম্বর প্লেট ফি/))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/আদায় করা যাবে না/)).toBeInTheDocument()
    expect(
      within(sheet).getByRole('button', { name: /পরিমাণ ঠিক করে সক্রিয় করুন/ }),
    ).toBeInTheDocument()
  })

  it('opens the history and lets a manager change the amount from a date', async () => {
    setup()
    await userEvent.click((await screen.findAllByText(/নিবন্ধন ফি \(দুই যাত্রী\)/))[0]!)
    const sheet = await screen.findByRole('dialog')
    await within(sheet).findByText('৳ ৯,০০০')
    expect(within(sheet).getByText('নির্ধারিত')).toBeInTheDocument() // the scheduled version
    expect(within(sheet).getByRole('button', { name: 'সম্পাদনা' })).toBeInTheDocument() // only future rows
    await userEvent.click(within(sheet).getByRole('button', { name: 'তারিখ থেকে পরিমাণ বদলান…' }))
    const dialog = (await screen.findAllByRole('dialog')).at(-1)!
    expect(within(dialog).getByLabelText('পরিমাণ (৳)')).toHaveValue('8000')
  })

  it('shows no edit controls to someone without fees_manage', async () => {
    setup(['page.settings'])
    await userEvent.click((await screen.findAllByText(/নিবন্ধন ফি \(দুই যাত্রী\)/))[0]!)
    const sheet = await screen.findByRole('dialog')
    await within(sheet).findByText('৳ ৯,০০০')
    await waitFor(() =>
      expect(
        within(sheet).queryByRole('button', { name: /বদলান|সক্রিয় করুন|সম্পাদনা|মুছুন/ }),
      ).toBeNull(),
    )
  })
})
