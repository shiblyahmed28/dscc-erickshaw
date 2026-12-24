import { screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { CallbackPage } from './CallbackPage'
import { NEXT_LOGIN_KEY } from './oidcConfig'
import { SignedOutPage } from './SignedOutPage'

const oidc = vi.hoisted(() => ({
  isAuthenticated: true,
  isLoading: false,
  error: undefined,
  user: null as null | { profile: { sub: string }; state?: unknown },
  settings: { redirect_uri: 'http://localhost/citizen/auth/callback' },
  signinRedirect: vi.fn(),
  signoutRedirect: vi.fn(),
}))
vi.mock('react-oidc-context', () => ({ useAuth: () => oidc }))

beforeEach(() => {
  oidc.signinRedirect.mockReset()
  oidc.signoutRedirect.mockReset()
  window.sessionStorage.clear()
})
afterEach(() => window.sessionStorage.clear())

describe('a new account signing in where somebody else is signed in', () => {
  const wanted = { account: 'new-person', login: '01712345678' }

  it('signs the other person out and remembers whom to sign in', async () => {
    oidc.user = { profile: { sub: 'other-person' }, state: wanted }
    renderWithProviders(<CallbackPage fallback="/home" />)
    await waitFor(() => expect(oidc.signoutRedirect).toHaveBeenCalledTimes(1))
    expect(window.sessionStorage.getItem(NEXT_LOGIN_KEY)).toBe('01712345678')
  })

  it('goes straight on when the right person came back, or nobody in particular was expected', () => {
    oidc.user = { profile: { sub: 'new-person' }, state: wanted }
    renderWithProviders(<CallbackPage fallback="/home" />)
    oidc.user = { profile: { sub: 'new-person' }, state: { returnTo: '/citizen/dues' } }
    renderWithProviders(<CallbackPage fallback="/home" />)
    expect(oidc.signoutRedirect).not.toHaveBeenCalled()
  })

  it('continues once from the signed-out page', async () => {
    window.sessionStorage.setItem(NEXT_LOGIN_KEY, '01712345678')
    renderWithProviders(<SignedOutPage />)
    await waitFor(() => expect(oidc.signinRedirect).toHaveBeenCalledTimes(1))
    expect(oidc.signinRedirect.mock.calls[0]?.[0]).toMatchObject({ login_hint: '01712345678' })
    expect(window.sessionStorage.getItem(NEXT_LOGIN_KEY)).toBeNull()
  })

  it('an ordinary sign-out stays on the page', () => {
    renderWithProviders(<SignedOutPage />)
    expect(screen.getByRole('button')).toBeInTheDocument()
    expect(oidc.signinRedirect).not.toHaveBeenCalled()
  })
})
