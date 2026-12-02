import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/nav.json'
import { renderWithProviders } from '@/test/utils'
import ModuleLandingPage from './pages/ModuleLandingPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', async (orig) => ({
  ...(await orig<typeof import('@/shared/api/client')>()),
  apiFetch: mocks.apiFetch,
}))
vi.mock('@/shared/auth/useMe', async (orig) => ({
  ...(await orig<typeof import('@/shared/auth/useMe')>()),
  useMe: () => mocks.me,
}))

function as(permissions: string[]) {
  mocks.me = {
    data: { id: 'u', permissions, scopes: {}, all_scope_codes: permissions, is_super_admin: false },
    isError: false,
  }
}

const at = (module: string) =>
  renderWithProviders(
    <Routes>
      <Route path="/modules/:module" element={<ModuleLandingPage />} />
    </Routes>,
    { route: `/modules/${module}` },
  )

beforeEach(() => mocks.apiFetch.mockReset())

describe('module landing page (X3.5)', () => {
  it('shows the counts in Bangla digits and only the pages the user may open', async () => {
    as(['page.users'])
    mocks.apiFetch.mockResolvedValue({
      module: 'administration',
      counts: [{ key: 'users', path: '/users', value: 12 }],
    })
    at('administration')
    const figure = await screen.findByRole('link', { name: new RegExp(bn.count.users) })
    expect(figure).toHaveTextContent('১২')
    expect(figure).toHaveAttribute('href', '/users')
    expect(screen.getByRole('link', { name: bn.item.users })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: bn.item.roles })).toBeNull()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/reports/modules/administration/')
  })

  it('says when a module has no page yet', async () => {
    as(['page.licences'])
    mocks.apiFetch.mockResolvedValue({ module: 'driving', counts: [] })
    at('driving')
    expect(await screen.findByText(bn.module.noPages)).toBeInTheDocument()
  })

  it('is a 404 for a module that does not exist', async () => {
    as([])
    at('nothing')
    expect(await screen.findByText('পাতাটি পাওয়া যায়নি')).toBeInTheDocument()
    expect(mocks.apiFetch).not.toHaveBeenCalled()
  })
})
