import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { RequireAuth } from './RequireAuth'

const auth = vi.hoisted(() => ({
  current: {} as Record<string, unknown>,
  hasParams: false,
}))

vi.mock('react-oidc-context', () => ({
  useAuth: () => auth.current,
  hasAuthParams: () => auth.hasParams,
}))

function setAuth(overrides: Record<string, unknown>) {
  auth.current = {
    isAuthenticated: false,
    isLoading: false,
    activeNavigator: undefined,
    error: undefined,
    signinRedirect: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  }
}

beforeEach(() => {
  auth.hasParams = false
})

describe('RequireAuth', () => {
  it('redirects an anonymous visitor to Keycloak once, with returnTo and ui_locales', () => {
    setAuth({})
    renderWithProviders(<RequireAuth>secret</RequireAuth>)
    const redirect = auth.current.signinRedirect as ReturnType<typeof vi.fn>
    expect(redirect).toHaveBeenCalledTimes(1)
    expect(redirect).toHaveBeenCalledWith({
      state: { returnTo: expect.stringContaining('/') as string },
      extraQueryParams: { ui_locales: 'bn' },
    })
    expect(screen.queryByText('secret')).toBeNull()
    expect(screen.getByRole('status')).toHaveTextContent('সাইন ইন করা হচ্ছে')
  })

  it('renders children for a signed-in user without redirecting', () => {
    setAuth({ isAuthenticated: true })
    renderWithProviders(<RequireAuth>secret</RequireAuth>)
    expect(screen.getByText('secret')).toBeInTheDocument()
    expect(auth.current.signinRedirect).not.toHaveBeenCalled()
  })

  it('waits while the provider is loading or processing a callback', () => {
    setAuth({ isLoading: true })
    renderWithProviders(<RequireAuth>secret</RequireAuth>)
    expect(auth.current.signinRedirect).not.toHaveBeenCalled()

    auth.hasParams = true
    setAuth({})
    renderWithProviders(<RequireAuth>secret</RequireAuth>)
    expect(auth.current.signinRedirect).not.toHaveBeenCalled()
  })

  it('shows an error with a retry instead of redirecting in a loop', () => {
    setAuth({ error: new Error('boom') })
    renderWithProviders(<RequireAuth>secret</RequireAuth>)
    expect(auth.current.signinRedirect).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('সাইন ইন করা যায়নি')
    expect(screen.getByRole('button', { name: 'আবার চেষ্টা করুন' })).toBeInTheDocument()
  })
})
