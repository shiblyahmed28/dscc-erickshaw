import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import CardSettingsPage from './pages/CardSettingsPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const current = {
  background: '#F4EE9A',
  size: 'A6',
  show_dates: ['registration', 'renewal', 'fitness'],
  crop_marks: false,
  size_mm: [105, 148],
  date_keys: ['registration', 'renewal', 'fitness'],
  sizes: ['A6', 'CR80'],
  rules: '<ol><li>নিয়ম</li></ol>',
  rules_is_draft: true,
  rules_max_chars: 6000,
  rules_font_pt: 7.1,
  rules_fit: true,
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
  URL.createObjectURL = vi.fn(() => 'blob:card')
  URL.revokeObjectURL = vi.fn()
})

describe('CardSettingsPage', () => {
  it('flags the rules as a draft, sends edited rules and saves for a manager', async () => {
    as(['page.settings', 'settings.card_manage'])
    renderWithProviders(<CardSettingsPage />)
    expect(await screen.findByTestId('rules-draft')).toHaveTextContent('খসড়া')
    const box = screen.getByLabelText(bn.card.rules)
    await userEvent.clear(box)
    await userEvent.type(box, 'নতুন')
    await userEvent.click(screen.getByRole('button', { name: bn.card.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/fleet/card-settings/',
        expect.objectContaining({
          method: 'PUT',
          body: expect.objectContaining({ rules: 'নতুন', size: 'A6' }),
        }),
      ),
    )
  })

  it('has no save button without the permission', async () => {
    as(['page.settings'])
    renderWithProviders(<CardSettingsPage />)
    await screen.findByTitle(bn.card.preview)
    expect(screen.queryByRole('button', { name: bn.card.save })).not.toBeInTheDocument()
  })
})
