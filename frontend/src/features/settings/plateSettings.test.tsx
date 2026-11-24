import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import PlateSettingsPage from './pages/PlateSettingsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const current = {
  background: '#F7D417',
  size: 'A5',
  custom_width_mm: 210,
  custom_height_mm: 148,
  vehicle_label: 'ই-রিকশা',
  show_dates: ['registration', 'renewal', 'fitness'],
  size_mm: [210, 148],
  date_keys: ['registration', 'renewal', 'fitness'],
}

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) =>
    Promise.resolve(path.includes('/preview/') ? { pdf_base64: 'JVBERg==' } : current),
  )
  URL.createObjectURL = vi.fn(() => 'blob:plate')
  URL.revokeObjectURL = vi.fn()
})

describe('PlateSettingsPage', () => {
  it('shows a preview, sends the changed dates and saves only for a manager', async () => {
    as(['page.settings', 'settings.plate_manage'])
    renderWithProviders(<PlateSettingsPage />)
    await screen.findByTitle(bn.plate.preview)
    await userEvent.click(screen.getByLabelText(bn.plate.date.fitness))
    await userEvent.click(screen.getByRole('button', { name: bn.plate.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/fleet/plate-settings/',
        expect.objectContaining({
          method: 'PUT',
          body: expect.objectContaining({ show_dates: ['registration', 'renewal'] }),
        }),
      ),
    )
  })

  it('has no save button without the permission', async () => {
    as(['page.settings'])
    renderWithProviders(<PlateSettingsPage />)
    await screen.findByTitle(bn.plate.preview)
    expect(screen.queryByRole('button', { name: bn.plate.save })).not.toBeInTheDocument()
  })
})
