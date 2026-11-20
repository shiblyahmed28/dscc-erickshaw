import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import UserDetailPage from './UserDetailPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const USER = {
  id: 'u1',
  email: 'clerk@example.com',
  user_type: 'STAFF',
  full_name_bn: 'কেরানি',
  full_name_en: 'Clerk',
  phone: '',
  job_role: 'Clerk',
  designation_bn: '',
  designation_en: '',
  posting_office: null,
  is_active: true,
  last_login: null,
  roles: [
    {
      id: 'a1',
      role: { id: 'r1', code: 'operator', name_bn: 'অপারেটর', name_en: 'Operator', rank: 10 },
      scope_type: 'OFFICE',
      scope_ids: ['o1'],
      valid_from: null,
      valid_to: null,
      status: 'ACTIVE',
    },
    {
      id: 'a2',
      role: { id: 'r2', code: 'officer', name_bn: 'কর্মকর্তা', name_en: 'Officer', rank: 20 },
      scope_type: 'ALL',
      scope_ids: [],
      valid_from: '2026-01-01',
      valid_to: '2026-02-01',
      status: 'ENDED',
    },
  ],
}
const calls = (method: string) => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === method)

function setup(permissions = ['page.users', 'user.manage', 'user.reset_password']) {
  mocks.me = { data: { permissions, scopes: {}, all_scope_codes: permissions }, isError: false }
  mocks.apiFetch.mockImplementation(
    (url: string, init?: { method?: string; body?: { mode?: string } }) => {
      if (url === '/iam/users/u1/') return Promise.resolve(USER)
      if (url === '/iam/roles/' || url === '/iam/offices/') return Promise.resolve([])
      if (url.endsWith('/reset-password/'))
        return Promise.resolve({
          temporary_password: init?.body?.mode === 'temporary' ? 'Tmp-Pass-1234-xY' : null,
        })
      if (url.startsWith('/iam/login-events/')) return Promise.resolve({ count: 0, results: [] })
      return Promise.resolve(USER)
    },
  )
  return renderWithProviders(
    <Routes>
      <Route path="/users/:id" element={<UserDetailPage />} />
    </Routes>,
    { route: '/users/u1' },
  )
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('UserDetailPage', () => {
  it('lists the roles with scope and status, ended ones included', async () => {
    setup()
    expect(await screen.findByRole('heading', { name: 'কেরানি' })).toBeInTheDocument()
    expect(screen.getByText('অপারেটর')).toBeInTheDocument()
    expect(screen.getByText('কর্মকর্তা')).toBeInTheDocument()
    expect(screen.getByText('শেষ')).toBeInTheDocument() // ENDED chip
    expect(screen.getAllByRole('button', { name: 'শেষ করুন' })).toHaveLength(1) // only the live one
  })

  it('disabling needs a typed reason and sends it', async () => {
    setup()
    await userEvent.click(await screen.findByRole('button', { name: 'বন্ধ করুন' }))
    const dialog = await screen.findByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'বন্ধ করুন' })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('কারণ'), 'চাকরি ছেড়েছেন')
    await userEvent.click(confirm)
    await waitFor(() => expect(calls('POST')).toHaveLength(1))
    expect(calls('POST')[0]).toEqual([
      '/iam/users/u1/disable/',
      { method: 'POST', body: { reason: 'চাকরি ছেড়েছেন' } },
    ])
  })

  it('shows a reset password once and forgets it when the dialog is closed', async () => {
    setup()
    await userEvent.click(await screen.findByRole('button', { name: 'পাসওয়ার্ড রিসেট' }))
    await userEvent.click(await screen.findByRole('button', { name: 'অস্থায়ী পাসওয়ার্ড দেখান' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByTestId('temporary-password')).toHaveTextContent('Tmp-Pass-1234-xY')
    await userEvent.click(within(dialog).getByRole('button', { name: 'আমি লিখে নিয়েছি' }))
    await waitFor(() => expect(screen.queryByText('Tmp-Pass-1234-xY')).toBeNull())
  })

  it('hides every action from a user who can only view', async () => {
    setup(['page.users'])
    await screen.findByRole('heading', { name: 'কেরানি' })
    for (const name of [
      'বন্ধ করুন',
      'প্রোফাইল সম্পাদনা',
      'পাসওয়ার্ড রিসেট',
      'সেটআপ ইমেইল আবার পাঠান',
      'রোল যোগ করুন',
      'শেষ করুন',
    ]) {
      expect(screen.queryByRole('button', { name: name })).toBeNull()
    }
  })

  it('says when the user does not exist', async () => {
    const { ApiError } = await import('@/shared/api/errors')
    mocks.me = {
      data: { permissions: ['page.users'], scopes: {}, all_scope_codes: [] },
      isError: false,
    }
    mocks.apiFetch.mockRejectedValue(
      new ApiError({
        status: 404,
        type: 'not_found',
        code: 'not_found',
        messageBn: '',
        messageEn: '',
      }),
    )
    renderWithProviders(
      <Routes>
        <Route path="/users/:id" element={<UserDetailPage />} />
      </Routes>,
      { route: '/users/zzz' },
    )
    expect(await screen.findByText('ব্যবহারকারী পাওয়া যায়নি')).toBeInTheDocument()
  })
})
