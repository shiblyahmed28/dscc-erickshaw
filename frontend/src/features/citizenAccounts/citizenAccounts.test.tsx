import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import CitizenAccountPage from './pages/CitizenAccountPage'
import CitizenAccountsPage from './pages/CitizenAccountsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({
  apiFetch: mocks.apiFetch,
  apiUrl: (p: string) => p,
  getAuthToken: () => Promise.resolve(null),
}))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const ROW = {
  id: 'a1',
  name_bn: 'রহিম উদ্দিন',
  name_en: 'RAHIM UDDIN',
  mobile: '+8801712344521',
  email: '',
  is_active: true,
  person_linked: true,
  link_verified: false,
  source: 'SIGNUP',
  created_at: '2026-12-01T05:00:00Z',
  last_login: null,
}
const DETAIL = {
  ...ROW,
  preferred_language: 'bn',
  username: '01712344521',
  email_verified: false,
  mobile_verified: true,
  verified_by_officer: null,
  keycloak: { available: true, linked: true, enabled: true },
  person: {
    id: 'p1',
    name_bn: 'রহিম উদ্দিন',
    name_en: 'RAHIM UDDIN',
    nid: '9991234567',
    nid_verify_status: 'UNVERIFIED',
    date_of_birth: '1990-05-01',
    present_address: 'ধানমন্ডি ৩',
    permanent_address: '',
    mobile: '+8801712344521',
    email: '',
    photo_url: '',
    link_verified: false,
  },
}
const ALL = [
  'page.citizen_accounts',
  'citizen_account.edit_profile',
  'citizen_account.edit_login',
  'citizen_account.reset_password',
  'citizen_account.set_password',
  'citizen_account.lock',
  'citizen_account.logout',
  'citizen_account.relink',
]
const calls = (method: string) => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === method)

function setup(permissions: string[], page: 'list' | 'one') {
  mocks.me = { data: { permissions, scopes: {}, all_scope_codes: permissions }, isError: false }
  mocks.apiFetch.mockImplementation((url: string) => {
    if (url.startsWith('/iam/citizen-accounts/a1/temporary-password/'))
      return Promise.resolve({ temporary_password: 'sample temporary value' })
    if (url.startsWith('/iam/citizen-accounts/a1/lock/'))
      return Promise.resolve({ ...DETAIL, is_active: false })
    if (url.startsWith('/iam/citizen-accounts/a1/applications/'))
      return Promise.resolve({
        count: 1,
        results: [
          {
            id: 'ap1',
            application_no: 'ERK-2026-000001',
            type: 'NEW',
            state: 'SUBMITTED',
            current_step: 'VERIFICATION',
            current_step_bn: 'যাচাইকরণ',
            current_step_en: 'Verification',
            created_at: '2026-12-02T05:00:00Z',
            submitted_at: null,
            created_by: 'COUNTER',
            link: '/applications/ap1',
          },
        ],
      })
    if (url.startsWith('/iam/citizen-accounts/a1/history/'))
      return Promise.resolve({
        count: 1,
        results: [
          {
            id: 1,
            at: '2026-12-02T05:00:00Z',
            actor: 'DSCC Admin',
            action: 'citizen_lock',
            entity: 'iam_user',
            before: { is_active: true },
            after: { action: 'citizen_lock', is_active: false },
          },
        ],
      })
    if (url.startsWith('/iam/citizen-accounts/a1/')) return Promise.resolve(DETAIL)
    return Promise.resolve({ count: 1, results: [ROW] })
  })
  return renderWithProviders(
    <Routes>
      <Route path="/citizen-accounts" element={<CitizenAccountsPage />} />
      <Route path="/citizen-accounts/:id" element={<CitizenAccountPage />} />
    </Routes>,
    { route: page === 'list' ? '/citizen-accounts' : '/citizen-accounts/a1' },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('the citizen accounts list', () => {
  it('lists the accounts with their contact and status', async () => {
    setup(ALL, 'list')
    expect(await screen.findByText('রহিম উদ্দিন')).toBeInTheDocument()
    expect(screen.getByText('+8801712344521')).toBeInTheDocument()
    expect(within(screen.getByRole('table')).getByText('সক্রিয়')).toBeInTheDocument()
  })

  it('sends a NID in a POST body and never in the address', async () => {
    const user = userEvent.setup()
    setup(ALL, 'list')
    await screen.findByText('রহিম উদ্দিন')
    await user.type(screen.getByLabelText('এনআইডি'), '9991234567')
    await user.click(screen.getByRole('button', { name: 'খুঁজুন' }))
    await waitFor(() => expect(calls('POST')).toHaveLength(1))
    const [url, init] = calls('POST')[0] as [string, { body: { nid: string } }]
    expect(url).toContain('/iam/citizen-accounts/search/')
    expect(url).not.toContain('9991234567')
    expect(init.body.nid).toBe('9991234567')
    for (const [u] of mocks.apiFetch.mock.calls as [string][]) expect(u).not.toContain('9991234567')
  })
})

describe('the citizen account profile', () => {
  it('shows the person with the NID in full and opens the applications tab on request', async () => {
    const user = userEvent.setup()
    setup(ALL, 'one')
    expect(await screen.findByText('9991234567')).toBeInTheDocument() // no masking (ADR-X01)
    expect(screen.getByText('01712344521')).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'আবেদন' }))
    expect(await screen.findByText('ERK-2026-000001')).toBeInTheDocument()
    expect(screen.getByText('কাউন্টার')).toBeInTheDocument() // created by the counter
    // codes are shown in words, as on the other pages (X11, I-62)
    expect(screen.getByText('যাচাইকরণ')).toBeInTheDocument()
    expect(screen.queryByText('SUBMITTED')).toBeNull()
    expect(screen.queryByText('NEW')).toBeNull()
  })

  it('shows the history as named actions with a field-by-field change', async () => {
    const user = userEvent.setup()
    setup(ALL, 'one')
    await screen.findByText('9991234567')
    await user.click(screen.getByRole('tab', { name: 'ইতিহাস' }))
    expect(await screen.findByText('অ্যাকাউন্ট লক')).toBeInTheDocument()
    await user.click(screen.getByText('বিস্তারিত দেখুন'))
    expect(screen.getByRole('rowheader', { name: /is_active/ })).toBeInTheDocument()
  })

  it('shows every action to a role that holds them all', async () => {
    setup(ALL, 'one')
    await screen.findByText('9991234567')
    for (const name of [
      'তথ্য সম্পাদনা',
      'লগইন তথ্য বদল',
      'রিসেট লিংক পাঠান',
      'অস্থায়ী পাসওয়ার্ড',
      'সব জায়গা থেকে বের করুন',
      'অন্য ব্যক্তির সাথে যুক্ত করুন',
      'লক করুন',
    ])
      expect(screen.getByRole('button', { name })).toBeInTheDocument()
  })

  it('shows a counter operator the reset link only', async () => {
    setup(['page.citizen_accounts', 'citizen_account.reset_password'], 'one')
    await screen.findByText('9991234567')
    expect(screen.getByRole('button', { name: 'রিসেট লিংক পাঠান' })).toBeInTheDocument()
    for (const name of ['তথ্য সম্পাদনা', 'লগইন তথ্য বদল', 'অস্থায়ী পাসওয়ার্ড', 'লক করুন'])
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
  })

  it('needs a reason to lock, then sends it', async () => {
    const user = userEvent.setup()
    setup(ALL, 'one')
    await screen.findByText('9991234567')
    await user.click(screen.getByRole('button', { name: 'লক করুন' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'লক করুন' })
    expect(confirm).toBeDisabled() // no reason yet
    await user.type(screen.getByRole('textbox'), 'প্রতারণার অভিযোগ')
    await user.click(confirm as HTMLElement)
    await waitFor(() => expect(calls('POST')).toHaveLength(1))
    expect(calls('POST')[0]?.[0]).toBe('/iam/citizen-accounts/a1/lock/')
    expect((calls('POST')[0]?.[1] as { body: { reason: string } }).body.reason).toBe(
      'প্রতারণার অভিযোগ',
    )
  })

  it('keeps the login form open with what was typed when the server refuses (B-141)', async () => {
    const user = userEvent.setup()
    setup(ALL, 'one')
    await screen.findByText('9991234567')
    const answer = mocks.apiFetch.getMockImplementation()
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) =>
      init?.method ? Promise.reject(new Error('refused')) : answer?.(url),
    )
    await user.click(screen.getByRole('button', { name: 'লগইন তথ্য বদল' }))
    const dialog = await screen.findByRole('dialog')
    const [mobile] = within(dialog).getAllByRole('textbox')
    await user.type(mobile as HTMLElement, '12345')
    await user.type(within(dialog).getByLabelText('কারণ'), 'নাগরিকের আবেদনে')
    await user.click(within(dialog).getByRole('button', { name: 'বদলান' }))
    expect(await within(dialog).findByRole('alert')).toBeInTheDocument()
    expect(mobile).toHaveValue('12345')
    expect(within(dialog).getByLabelText('কারণ')).toHaveValue('নাগরিকের আবেদনে')
  })

  it('shows the temporary password once, in its own dialog', async () => {
    const user = userEvent.setup()
    setup(ALL, 'one')
    await screen.findByText('9991234567')
    await user.click(screen.getByRole('button', { name: 'অস্থায়ী পাসওয়ার্ড' }))
    await user.click(await screen.findByRole('button', { name: 'পাসওয়ার্ড তৈরি করুন' }))
    expect(await screen.findByTestId('temporary-password')).toHaveTextContent(
      'sample temporary value',
    )
    await user.click(screen.getByRole('button', { name: /লিখে নিয়েছি|noted/i }))
    await waitFor(() => expect(screen.queryByTestId('temporary-password')).not.toBeInTheDocument())
  })
})
