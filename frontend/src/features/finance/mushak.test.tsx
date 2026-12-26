import { screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bnFinance from '@/locales/bn/finance.json'
import bnSettings from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import { MushakSettingsCard } from '../settings/components/MushakSettingsCard'
import MushakPage from './pages/MushakPage'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({
  apiFetch: mocks.apiFetch,
  apiUrl: (p: string) => p,
  getAuthToken: () => Promise.resolve(null),
}))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

const row = (over: Record<string, unknown> = {}) => ({
  id: 'm1',
  serial: '৬.৩-২০২৬-২৭-০০০০০০১',
  fiscal_year: '2026-27',
  issued_at: '2026-11-24T04:00:00Z',
  status: 'ISSUED',
  cancel_reason: '',
  invoice_no: 'INV-1',
  payer_name_bn: 'রহিম',
  payer_name_en: 'Rahim',
  zone_code: 'Z1',
  fees: ['FITNESS'],
  base_amount: '1000.00',
  vat_amount: '150.00',
  tax_amount: '0.00',
  total_amount: '1150.00',
  has_pdf: true,
  ...over,
})
const settings = {
  bin: '',
  bin_pending: true,
  supplier_name_bn: 'ঢাকা',
  supplier_name_en: 'Dhaka',
  supplier_address_bn: '',
  supplier_address_en: '',
}

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  mocks.apiFetch.mockImplementation((path: string) => {
    if (path.startsWith('/finance/mushak-settings')) return Promise.resolve(settings)
    if (path.startsWith('/finance/vat-summary'))
      return Promise.resolve({
        documents: 1, base: '1000.00', vat: '150.00', tax: '0.00', total: '1150.00',
        refund_vat: '0.00', net_vat: '150.00', cancelled_documents: 0, cancelled_vat: '0.00',
        periods: [{ period: '2026-11', count: 1, base: '1000.00', vat: '150.00', tax: '0.00', total: '1150.00' }],
        by_fee: [],
      }) // prettier-ignore
    if (path.startsWith('/finance/mushak/'))
      return Promise.resolve({
        count: 2,
        next: null,
        previous: null,
        results: [
          row(),
          row({ id: 'm2', serial: 'X-2', status: 'CANCELLED', cancel_reason: 'Dup' }),
        ],
      })
    return Promise.resolve({})
  })
})

describe('MushakPage', () => {
  it('lists the register with a BIN-pending notice and offers cancel only with the permission', async () => {
    as(['finance.mushak_view'])
    renderWithProviders(<MushakPage />)
    expect(await screen.findByText('৬.৩-২০২৬-২৭-০০০০০০১')).toBeInTheDocument()
    expect(screen.getByText('Dup')).toBeInTheDocument()
    expect(await screen.findByRole('status')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: bnFinance.mushak.cancel })).not.toBeInTheDocument()
    // making the PDF again is a write too, and the server refuses it (B-143)
    expect(
      screen.queryByRole('button', { name: bnFinance.mushak.regenerate }),
    ).not.toBeInTheDocument()
  })

  it('shows the cancel button to a user who may cancel, and the VAT summary tab', async () => {
    as(['finance.mushak_view', 'finance.mushak_cancel'])
    renderWithProviders(<MushakPage />)
    await userEvent.click(await screen.findByRole('button', { name: bnFinance.mushak.cancel }))
    // B-121: closing the dialog and cancelling the invoice must not share one word
    const words = within(await screen.findByRole('dialog'))
      .getAllByRole('button')
      .map((b) => b.textContent)
    expect(new Set(words).size).toBe(words.length)
    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('tab', { name: bnFinance.mushak.tab.summary }))
    expect(await screen.findByTestId('vat-summary')).toBeInTheDocument()
    expect(screen.getByText('২০২৬-১১')).toBeInTheDocument()
  })
})

describe('MushakSettingsCard', () => {
  it('saves the BIN only for a user with finance.tax_manage', async () => {
    as(['finance.tax_manage'])
    renderWithProviders(<MushakSettingsCard />)
    const input = await screen.findByLabelText(/ডিএসসিসি বিআইএন/)
    await userEvent.type(input, '123456789')
    await userEvent.click(screen.getByRole('button', { name: bnSettings.mushak.save }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/finance/mushak-settings/',
        expect.objectContaining({ method: 'PUT' }),
      ),
    )
  })

  it('has no save button without the permission', async () => {
    as(['finance.mushak_view'])
    renderWithProviders(<MushakSettingsCard />)
    await screen.findByLabelText(/ডিএসসিসি বিআইএন/)
    expect(screen.queryByRole('button', { name: bnSettings.mushak.save })).not.toBeInTheDocument()
  })
})
