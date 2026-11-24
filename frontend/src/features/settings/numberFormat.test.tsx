import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bn from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import NumberFormatPage from './pages/NumberFormatPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const current = {
  use_city_prefix: true,
  city_prefix_bn: 'ঢাকা দক্ষিণ',
  city_prefix_en: 'Dhaka South',
  zone_part_mode: 'BANGLA_LETTER',
  zone_fixed_bn: 'ই',
  zone_fixed_en: 'E',
  separator: '-',
  serial_digits: 5,
  serial_limit: 99999,
  label_bn: 'ই-রিকশা নিবন্ধন নম্বর',
}

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string, init?: { method?: string; body?: unknown }) => {
    if (path.includes('/preview/')) {
      const b = init?.body as { use_city_prefix: boolean }
      return Promise.resolve({
        bn: b.use_city_prefix ? 'ঢাকা দক্ষিণ-ক-০৭-০০০০১' : 'ক-০৭-০০০০১',
        en: b.use_city_prefix ? 'Dhaka South-KA-07-00001' : 'KA-07-00001',
        serial_limit: 99999,
        today_bn: '১ বৈশাখ ১৪৩৩ বঙ্গাব্দ',
        today_gregorian_bn: '১৪ এপ্রিল ২০২৬ খ্রিস্টাব্দ',
      })
    }
    return Promise.resolve(current)
  })
})

describe('NumberFormatPage', () => {
  it('previews live when the prefix is switched off, and saves only for a manager', async () => {
    as(['page.settings', 'settings.number_format_manage'])
    renderWithProviders(<NumberFormatPage />)
    const box = await screen.findByTestId('number-preview')
    await waitFor(() => expect(box).toHaveTextContent('ঢাকা দক্ষিণ-ক-০৭-০০০০১'))
    await userEvent.click(screen.getByLabelText(bn.numberFormat.usePrefix))
    await waitFor(() =>
      expect(box).toHaveTextContent('Dhaka South-KA-07-00001'.replace('Dhaka South-', '')),
    )
    expect(box).not.toHaveTextContent('Dhaka South')
    await userEvent.click(screen.getByRole('button', { name: bn.numberFormat.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/fleet/number-format/',
        expect.objectContaining({ method: 'PUT' }),
      ),
    )
  })

  it('has no save button without the permission', async () => {
    as(['page.settings'])
    renderWithProviders(<NumberFormatPage />)
    await screen.findByTestId('number-preview')
    expect(screen.queryByRole('button', { name: bn.numberFormat.save })).not.toBeInTheDocument()
  })
})
