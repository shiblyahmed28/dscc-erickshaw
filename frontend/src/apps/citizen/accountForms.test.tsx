import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { setActAs } from '@/shared/api/actAs'
import { AddContactCard } from './components/AddContactCard'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import RegisterPage from './pages/RegisterPage'
import SetPasswordPage from './pages/SetPasswordPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  signinRedirect: vi.fn(),
  me: { data: undefined as unknown },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('react-oidc-context', () => ({
  useAuth: () => ({ signinRedirect: mocks.signinRedirect, isAuthenticated: false }),
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

const GOOD = `Aa1-${Math.random().toString(16).slice(2, 14)}`

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.signinRedirect.mockReset()
  mocks.me = { data: undefined }
})

describe('register (W2.1)', () => {
  it('asks for the contact and name, sends the code, then takes code and password', async () => {
    const user = userEvent.setup()
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: '+8801712345678' })
      .mockResolvedValueOnce({ login: '01712345678' })
    renderWithProviders(<RegisterPage />)
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), '01712345678')
    await user.type(screen.getByLabelText(/নাম \(বাংলায়\)/), 'রহিম উদ্দিন')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    expect(await screen.findByText(/\+8801712345678/)).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenNthCalledWith(
      1,
      '/public/citizen/code/',
      expect.objectContaining({
        body: expect.objectContaining({ contact: '01712345678', purpose: 'SIGNUP' }),
      }),
    )
    await user.type(screen.getByLabelText('৬ সংখ্যার কোড'), '123456')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }))
    await waitFor(() => expect(mocks.signinRedirect).toHaveBeenCalled())
    expect(mocks.apiFetch).toHaveBeenNthCalledWith(
      2,
      '/public/citizen/signup/',
      expect.objectContaining({
        body: {
          contact: '01712345678',
          code: '123456',
          password: GOOD,
          full_name_bn: 'রহিম উদ্দিন',
          full_name_en: '',
          // X8.2: the code arrives by SMS unless the citizen asks for e-mail
          channel: 'SMS',
        },
      }),
    )
    expect(mocks.signinRedirect.mock.calls[0]?.[0]).toMatchObject({ login_hint: '01712345678' })
  })

  it('sends the code by e-mail when the citizen asks for e-mail (X8.2)', async () => {
    const user = userEvent.setup()
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: 'a@example.com' })
      .mockResolvedValueOnce({ login: 'a@example.com' })
    renderWithProviders(<RegisterPage />)
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), 'a@example.com')
    await user.type(screen.getByLabelText(/নাম \(বাংলায়\)/), 'রহিম উদ্দিন')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    expect(mocks.apiFetch).toHaveBeenNthCalledWith(
      1,
      '/public/citizen/code/',
      expect.objectContaining({
        body: expect.objectContaining({ contact: 'a@example.com', channel: 'EMAIL' }),
      }),
    )
    await user.type(screen.getByLabelText('৬ সংখ্যার কোড'), '123456')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }))
    await waitFor(() => expect(mocks.signinRedirect).toHaveBeenCalled())
    expect(mocks.apiFetch).toHaveBeenNthCalledWith(
      2,
      '/public/citizen/signup/',
      expect.objectContaining({ body: expect.objectContaining({ channel: 'EMAIL' }) }),
    )
  })

  it('shows every missing field of an empty form at once', async () => {
    const user = userEvent.setup()
    renderWithProviders(<RegisterPage />)
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await waitFor(() => expect(screen.getAllByRole('alert')).toHaveLength(2))
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('sends nothing when the name is missing', async () => {
    const user = userEvent.setup()
    renderWithProviders(<RegisterPage />)
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), 'a@example.com')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })

  it('keeps a weak or mismatching password on the page', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValueOnce({ contact_hint: 'a@example.com' })
    renderWithProviders(<RegisterPage />)
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), 'a@example.com')
    await user.type(screen.getByLabelText(/নাম \(বাংলায়\)/), 'ক')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await screen.findByLabelText('৬ সংখ্যার কোড')
    await user.type(screen.getByLabelText('৬ সংখ্যার কোড'), '123456')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), 'short')
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), 'short')
    await user.click(screen.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }))
    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0)
    expect(mocks.apiFetch).toHaveBeenCalledTimes(1) // only the code request
  })

  it('shows the server message when the code is wrong', async () => {
    const user = userEvent.setup()
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: 'a@example.com' })
      .mockRejectedValueOnce(new Error('boom'))
    renderWithProviders(<RegisterPage />)
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), 'a@example.com')
    await user.type(screen.getByLabelText(/নাম \(বাংলায়\)/), 'ক')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await screen.findByLabelText('৬ সংখ্যার কোড')
    await user.type(screen.getByLabelText('৬ সংখ্যার কোড'), '123456')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(mocks.signinRedirect).not.toHaveBeenCalled()
  })
})

// X18-T9 (B-027): Bangla-digit codes were refused as not six digits
describe('a code typed in Bangla digits', () => {
  it('is accepted at sign-up and sent as ASCII', async () => {
    const user = userEvent.setup()
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: '+8801712345678' })
      .mockResolvedValueOnce({ login: '01712345678' })
    renderWithProviders(<RegisterPage />)
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), '01712345678')
    await user.type(screen.getByLabelText(/নাম \(বাংলায়\)/), 'রহিম উদ্দিন')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await user.type(await screen.findByLabelText('৬ সংখ্যার কোড'), '১২৩৪৫৬')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'আমার অ্যাকাউন্ট খুলুন' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(2))
    expect(mocks.apiFetch.mock.calls[1]?.[1]).toMatchObject({ body: { code: '123456' } })
  })
})

describe('forgot password and the counter link (W2.1)', () => {
  it('sends a reset code, then saves the new password and signs in', async () => {
    const user = userEvent.setup()
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: 'a@example.com' })
      .mockResolvedValueOnce({ ok: true, login: 'a@example.com' })
    renderWithProviders(<ForgotPasswordPage />)
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.type(screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/), 'a@example.com')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await screen.findByLabelText('৬ সংখ্যার কোড')
    expect(mocks.apiFetch.mock.calls[0]?.[1]).toMatchObject({ body: { purpose: 'RESET' } })
    await user.type(screen.getByLabelText('৬ সংখ্যার কোড'), '654321')
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'নতুন পাসওয়ার্ড সংরক্ষণ করুন' }))
    await waitFor(() => expect(mocks.signinRedirect).toHaveBeenCalled())
    expect(mocks.apiFetch.mock.calls[1]?.[0]).toBe('/public/citizen/password-reset/')
    expect(mocks.signinRedirect.mock.calls[0]?.[0]).toMatchObject({ login_hint: 'a@example.com' })
  })

  it('the set-password page posts the token from the link', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValueOnce({ ok: true, login: '01712345678' })
    renderWithProviders(<SetPasswordPage />, { route: '/set-password?token=abc-123' })
    await user.type(screen.getByLabelText('পাসওয়ার্ড'), GOOD)
    await user.type(screen.getByLabelText('পাসওয়ার্ডটি আবার লিখুন'), GOOD)
    await user.click(screen.getByRole('button', { name: 'পাসওয়ার্ড সংরক্ষণ করুন' }))
    await waitFor(() => expect(mocks.signinRedirect).toHaveBeenCalled())
    expect(mocks.apiFetch).toHaveBeenCalledWith('/public/citizen/set-password/', {
      method: 'POST',
      body: { token: 'abc-123', password: GOOD },
    })
    expect(mocks.signinRedirect.mock.calls[0]?.[0]).toMatchObject({ login_hint: '01712345678' })
  })

  it('the set-password button is off without a token', () => {
    renderWithProviders(<SetPasswordPage />, { route: '/set-password' })
    expect(screen.getByRole('button', { name: 'পাসওয়ার্ড সংরক্ষণ করুন' })).toBeDisabled()
  })
})

describe('add the second contact', () => {
  it('is hidden while a super admin acts as a citizen: it would change their own account', () => {
    setActAs('citizen', { id: 'c-1', label: 'Rahim · 017', name: 'Rahim' })
    mocks.me = { data: { contacts: { email: true, mobile: false } } }
    renderWithProviders(<AddContactCard />)
    expect(screen.queryByTestId('add-contact')).not.toBeInTheDocument()
    setActAs('citizen', null)
  })

  it('is hidden when both contacts are set and asks for the missing one otherwise', async () => {
    mocks.me = { data: { contacts: { email: true, mobile: true } } }
    const { unmount } = renderWithProviders(<AddContactCard />)
    expect(screen.queryByTestId('add-contact')).not.toBeInTheDocument()
    unmount()

    const user = userEvent.setup()
    mocks.me = { data: { contacts: { email: true, mobile: false } } }
    mocks.apiFetch
      .mockResolvedValueOnce({ contact_hint: '+8801712345678' })
      .mockResolvedValueOnce({})
    renderWithProviders(<AddContactCard />)
    expect(screen.getByText('আপনার মোবাইল নম্বর যোগ করুন')).toBeInTheDocument()
    await user.type(screen.getByLabelText('মোবাইল নম্বর'), '01712345678')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await user.type(await screen.findByLabelText('৬ সংখ্যার কোড'), '123456')
    await user.click(screen.getByRole('button', { name: 'নিশ্চিত করুন' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenLastCalledWith('/iam/me/contact/confirm/', {
        method: 'POST',
        body: { contact: '01712345678', code: '123456' },
      }),
    )
  })
  it('offers the number of the profile', () => {
    mocks.me = { data: { contacts: { email: true, mobile: false } } }
    renderWithProviders(<AddContactCard known={{ mobile: '+8801712345678', email: '' }} />)
    expect(screen.getByLabelText('মোবাইল নম্বর')).toHaveValue('+8801712345678')
    expect(screen.getByRole('button', { name: 'কোড পাঠান' })).toBeEnabled()
  })
})

describe('the address and the chosen channel (B-140)', () => {
  it('says which channel to choose instead of calling a good address wrong', async () => {
    const user = userEvent.setup()
    mocks.apiFetch.mockResolvedValue({ contact_hint: 'nasrin@example.com' })
    renderWithProviders(<ForgotPasswordPage />)
    const contact = screen.getByLabelText(/মোবাইল নম্বর বা ইমেইল/)
    await user.type(contact, 'nasrin@example.com')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    expect(await screen.findByText(/উপরে ‘ইমেইল’ বেছে নিন/)).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
    await user.click(screen.getByRole('radio', { name: /ইমেইল/ }))
    await user.clear(contact)
    await user.type(contact, '01712345678')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    expect(await screen.findByText(/উপরে ‘টেক্সট বার্তা’ বেছে নিন/)).toBeInTheDocument()
    await user.clear(contact)
    await user.type(contact, 'nasrin@example.com')
    await user.click(screen.getByRole('button', { name: 'কোড পাঠান' }))
    await waitFor(() => expect(mocks.apiFetch).toHaveBeenCalledTimes(1))
  })
})
