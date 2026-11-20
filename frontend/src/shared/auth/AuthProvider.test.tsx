import { render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiFetch, setAuthTokenGetter, setUnauthorizedHandler } from '@/shared/api/client'
import { renderWithProviders } from '@/test/utils'
import { AppAuthProvider } from './AuthProvider'

const oidc = vi.hoisted(() => ({
  user: { access_token: 'tok-1' } as { access_token: string } | null,
  signinSilent: vi.fn(),
  signinRedirect: vi.fn(),
}))

vi.mock('react-oidc-context', () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useAuth: () => oidc,
}))

afterEach(() => {
  vi.unstubAllGlobals()
  setAuthTokenGetter(() => null)
  setUnauthorizedHandler(null)
  oidc.signinSilent.mockReset()
  oidc.signinRedirect.mockReset()
})

describe('AppAuthProvider wiring', () => {
  it('feeds the current access token to the API client', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () => new Response('{}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    renderWithProviders(<AppAuthProvider app="officer">child</AppAuthProvider>)
    await apiFetch('/iam/me/')
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer tok-1')
  })

  it('on 401 renews silently once and retries with the new token', async () => {
    oidc.signinSilent.mockResolvedValue({ access_token: 'tok-2' })
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response('{"type":"permission","code":"not_authenticated"}', { status: 401 }),
      )
      .mockResolvedValueOnce(new Response('{"ok":true}', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    render(<AppAuthProvider app="officer">child</AppAuthProvider>, { wrapper: Wrapper })
    await waitFor(() => expect(setAuthTokenGetter).toBeDefined())
    // after renewal the provider's user changes: simulate by updating the mocked user
    oidc.signinSilent.mockImplementation(async () => {
      oidc.user = { access_token: 'tok-2' }
      return oidc.user
    })
    await expect(apiFetch('/iam/me/')).resolves.toEqual({ ok: true })
    expect(oidc.signinSilent).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('redirects to login when the silent renewal fails', async () => {
    oidc.signinSilent.mockRejectedValue(new Error('no session'))
    oidc.signinRedirect.mockResolvedValue(undefined)
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('{"code":"not_authenticated"}', { status: 401 })),
    )
    renderWithProviders(<AppAuthProvider app="officer">child</AppAuthProvider>)
    await expect(apiFetch('/iam/me/')).rejects.toMatchObject({ status: 401 })
    expect(oidc.signinRedirect).toHaveBeenCalledOnce()
  })
})

function Wrapper({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
