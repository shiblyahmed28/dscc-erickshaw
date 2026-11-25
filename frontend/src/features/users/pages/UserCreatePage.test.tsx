import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import UserCreatePage from './UserCreatePage'

const mocks = vi.hoisted(() => ({ apiFetch: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))

const ROLES = [
  {
    id: 'role-op',
    code: 'data_entry_operator',
    name_bn: 'ডেটা এন্ট্রি অপারেটর',
    name_en: 'Data entry operator',
    is_active: true,
    organisation_kind: 'DSCC',
    rank: 10,
  },
]
const ORGANISATIONS = [
  {
    id: 'org-dscc',
    code: 'DSCC',
    kind: 'DSCC',
    name_bn: 'ডিএসসিসি',
    name_en: 'DSCC',
    is_active: true,
  },
]
const OFFICES = [
  { id: 'off-hq', code: 'HQ', name_bn: 'নগর ভবন', name_en: 'Nagar Bhaban', is_active: true },
]
const ZONES = [
  {
    id: 'z3',
    code: 'Z3',
    area_code_bn: 'গ',
    area_code_en: 'GA',
    name_bn: 'পূর্ব অঞ্চল',
    name_en: 'East zone',
    colour_hex: '#7B4BC4',
  },
]
const WARDS = [
  { id: 'w40', number: 40, name_bn: 'ওয়ার্ড ৪০', name_en: 'Ward 40', op_zone_code: 'Z3' },
]
const CREATED = {
  id: 'u-new',
  email: 'clerk1@example.com',
  temporary_password: 'Zx9-Temp-Pass-42!',
  roles: [],
}
const posts = () => mocks.apiFetch.mock.calls.filter((c) => c[1]?.method === 'POST')

function setup(created: Record<string, unknown> = CREATED) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    if (url === '/iam/roles/') return Promise.resolve(ROLES)
    if (url === '/iam/offices/') return Promise.resolve(OFFICES)
    if (url === '/iam/organisations/') return Promise.resolve(ORGANISATIONS)
    if (url === '/geo/op-zones/') return Promise.resolve(ZONES)
    if (url === '/geo/wards/') return Promise.resolve(WARDS)
    if (url === '/iam/users/' && init?.method === 'POST') return Promise.resolve(created)
    return Promise.resolve({})
  })
  return renderWithProviders(
    <Routes>
      <Route path="/users/new" element={<UserCreatePage />} />
      <Route path="/users/:id" element={<p>detail page</p>} />
    </Routes>,
    { route: '/users/new' },
  )
}

async function fillBasics() {
  await userEvent.type(await screen.findByLabelText('ইমেইল (লগইনে ব্যবহৃত)'), 'clerk1@example.com')
  await userEvent.type(screen.getByLabelText('পূর্ণ নাম (বাংলা)'), 'কেরানি এক')
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
})

describe('UserCreatePage', () => {
  it('validates required fields in the browser before sending anything', async () => {
    setup()
    await userEvent.click(await screen.findByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    expect((await screen.findAllByText('এই ঘরটি পূরণ করা আবশ্যক')).length).toBe(2)
    await userEvent.type(screen.getByLabelText('ইমেইল (লগইনে ব্যবহৃত)'), 'not-an-email')
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    expect(await screen.findByText('সঠিক ইমেইল ঠিকানা দিন')).toBeInTheDocument()
    expect(posts()).toHaveLength(0)
  })

  it('needs at least one place unless the scope is All DSCC', async () => {
    setup()
    await fillBasics()
    await userEvent.click(screen.getByRole('button', { name: 'রোল যোগ করুন' }))
    await userEvent.selectOptions(screen.getByLabelText('রোল'), 'role-op')
    await userEvent.selectOptions(screen.getByLabelText('পরিসর'), 'OFFICE')
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    expect(await screen.findByText(/অন্তত একটি স্থান বাছাই করুন/)).toBeInTheDocument()
    expect(posts()).toHaveLength(0)

    await userEvent.click(screen.getByRole('checkbox', { name: 'নগর ভবন' }))
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(posts()[0]?.[1].body).toMatchObject({
      email: 'clerk1@example.com',
      password_mode: 'temporary',
      roles: [{ role_id: 'role-op', scope_type: 'OFFICE', scope_ids: ['off-hq'] }],
    })
  })

  it('offers zone and ward pickers with the real zones and wards', async () => {
    setup()
    await userEvent.click(await screen.findByRole('button', { name: 'রোল যোগ করুন' }))
    await userEvent.selectOptions(screen.getByLabelText('পরিসর'), 'OP_ZONE')
    expect(await screen.findByRole('checkbox', { name: /পূর্ব অঞ্চল/ })).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('পরিসর'), 'WARD')
    expect(await screen.findByRole('checkbox', { name: /ওয়ার্ড ৪০/ })).toBeInTheDocument()
    expect(screen.queryByText(/ভূগোল-তথ্য যুক্ত হলে/)).toBeNull()
  })

  it('sends the chosen zone as the scope', async () => {
    setup()
    await fillBasics()
    await userEvent.click(screen.getByRole('button', { name: 'রোল যোগ করুন' }))
    await userEvent.selectOptions(screen.getByLabelText('রোল'), 'role-op')
    await userEvent.selectOptions(screen.getByLabelText('পরিসর'), 'OP_ZONE')
    await userEvent.click(await screen.findByRole('checkbox', { name: /পূর্ব অঞ্চল/ }))
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    await waitFor(() => expect(posts()).toHaveLength(1))
    expect(posts()[0]?.[1].body).toMatchObject({
      roles: [{ role_id: 'role-op', scope_type: 'OP_ZONE', scope_ids: ['z3'] }],
    })
  })

  it('shows the temporary password once, and it is gone after closing', async () => {
    setup()
    await fillBasics()
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByTestId('temporary-password')).toHaveTextContent('Zx9-Temp-Pass-42!')
    await userEvent.click(within(dialog).getByRole('button', { name: 'আমি লিখে নিয়েছি' }))
    expect(await screen.findByText('detail page')).toBeInTheDocument()
    expect(screen.queryByText('Zx9-Temp-Pass-42!')).toBeNull()
  })

  it('goes straight to the user when an email link was chosen', async () => {
    setup({ ...CREATED, temporary_password: null })
    await fillBasics()
    await userEvent.click(screen.getByLabelText(/সেটআপ লিংক ইমেইলে পাঠান/))
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    expect(await screen.findByText('detail page')).toBeInTheDocument()
    expect(posts()[0]?.[1].body).toMatchObject({ password_mode: 'email_link' })
  })

  it('shows the server message when creation fails', async () => {
    const { ApiError } = await import('@/shared/api/errors')
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/iam/roles/') return Promise.resolve(ROLES)
      if (url === '/iam/offices/') return Promise.resolve(OFFICES)
      if (url === '/iam/organisations/') return Promise.resolve(ORGANISATIONS)
      if (init?.method === 'POST')
        return Promise.reject(
          new ApiError({
            status: 409,
            type: 'conflict',
            code: 'USER_EMAIL_EXISTS',
            messageBn: 'এই ইমেইলে অ্যাকাউন্ট আছে।',
            messageEn: 'An account exists.',
          }),
        )
      return Promise.resolve({})
    })
    renderWithProviders(<UserCreatePage />, { route: '/users/new' })
    await fillBasics()
    await userEvent.click(screen.getByRole('button', { name: 'ব্যবহারকারী তৈরি করুন' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('এই ইমেইলে অ্যাকাউন্ট আছে।')
  })
})
