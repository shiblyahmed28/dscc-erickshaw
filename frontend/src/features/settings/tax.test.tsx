import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import bnFinance from '@/locales/bn/finance.json'
import bn from '@/locales/bn/settings.json'
import { renderWithProviders } from '@/test/utils'
import { FeeBreakdown, type FeeSummary } from '../finance/components/FeeBreakdown'
import TaxPage from './pages/TaxPage'
import type { TaxOverview, TaxVersion } from './types'

const mocks = vi.hoisted(() => ({
  apiFetch: vi.fn(),
  me: { data: undefined as unknown, isError: false },
}))
vi.mock('@/shared/api/client', () => ({ apiFetch: mocks.apiFetch }))
vi.mock('@/shared/auth/useMe', () => ({ useMe: () => mocks.me }))

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: [], is_super_admin: false },
    isError: false,
  }
}

const version = (over: Partial<TaxVersion> = {}): TaxVersion => ({
  id: 'v1',
  vat_rate: '15.00',
  vat_label_bn: 'ভ্যাট',
  vat_label_en: 'VAT',
  tax_mode: 'PERCENT',
  tax_value: '0.00',
  tax_label_bn: 'কর',
  tax_label_en: 'Tax',
  show_tax_when_zero: false,
  gazette_ref: 'DSCC',
  effective_from: '2026-10-29',
  effective_to: null,
  status: 'CURRENT',
  editable: false,
  ...over,
})

beforeEach(() => mocks.apiFetch.mockReset())

describe('FeeBreakdown', () => {
  const base: FeeSummary = {
    base: '1000.00',
    vat: '150.00',
    tax: '0.00',
    total: '1150.00',
    show_tax: false,
    vat_rate: '15.00',
  }

  it('shows the base, VAT with its rate and the total, and hides Tax while it is zero', () => {
    renderWithProviders(<FeeBreakdown summary={base} />)
    const box = within(screen.getByTestId('fee-breakdown'))
    expect(box.getByText(bnFinance.breakdown.base)).toBeInTheDocument()
    expect(box.getByText(/ভ্যাট \(১৫%\)/)).toBeInTheDocument()
    expect(box.getByText(bnFinance.breakdown.total)).toBeInTheDocument()
    expect(box.getByText(/১,১৫০/)).toBeInTheDocument()
    expect(box.queryByText(bnFinance.breakdown.tax)).toBeNull()
  })

  it('shows Tax with its rate once it is charged', () => {
    renderWithProviders(
      <FeeBreakdown
        summary={{
          ...base,
          tax: '150.00',
          total: '1300.00',
          show_tax: true,
          tax_mode: 'PERCENT',
          tax_rate: '15.00',
        }}
      />,
    )
    const box = within(screen.getByTestId('fee-breakdown'))
    expect(box.getByText(/কর \(১৫%\)/)).toBeInTheDocument()
    expect(box.getByText(/১,৩০০/)).toBeInTheDocument()
  })
})

describe('TaxPage', () => {
  const overview: TaxOverview = { current: version(), versions: [version()] }

  it('shows the rates in force and the history, and offers a change only to those who may', async () => {
    mocks.apiFetch.mockResolvedValue(overview)
    as(['page.settings'])
    const { unmount } = renderWithProviders(<TaxPage />)
    expect(await screen.findByTestId('tax-current')).toHaveTextContent('ভ্যাট ১৫%')
    expect(screen.getByTestId('tax-current')).toHaveTextContent(bn.tax.taxNone)
    expect(screen.queryByRole('button', { name: bn.tax.change })).toBeNull()
    unmount()
    as(['page.settings', 'finance.tax_manage'])
    renderWithProviders(<TaxPage />)
    expect(await screen.findByRole('button', { name: bn.tax.change })).toBeInTheDocument()
  })

  it('runs the calculator on the server and shows base, VAT, Tax and the total', async () => {
    mocks.apiFetch.mockImplementation((url?: string) =>
      Promise.resolve(
        (url ?? '').includes('/preview/')
          ? { base: '1000.00', vat: '150.00', tax: '150.00', total: '1300.00' }
          : overview,
      ),
    )
    as(['page.settings'])
    renderWithProviders(<TaxPage />)
    await screen.findByTestId('tax-current')
    await userEvent.click(screen.getByRole('button', { name: bn.tax.calculate }))
    const out = await screen.findByTestId('tax-calc')
    expect(within(out).getByText(bn.tax.calcTotal)).toBeInTheDocument()
    expect(within(out).getByText(/১,৩০০/)).toBeInTheDocument()
    await waitFor(() =>
      expect(
        mocks.apiFetch.mock.calls.some(
          ([u, i]) => String(u).endsWith('/preview/') && i?.body?.vat_rate === '15',
        ),
      ).toBe(true),
    )
  })
})
