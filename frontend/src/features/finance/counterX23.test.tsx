import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import finance from '@/locales/bn/finance.json'
import { renderWithProviders } from '@/test/utils'
import { ApplicationPaymentsPanel } from './components/ApplicationPaymentsPanel'
import CounterPaymentPage from './pages/CounterPaymentPage'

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

function as(perms: string[]) {
  mocks.me = {
    data: { permissions: perms, scopes: {}, all_scope_codes: perms, is_super_admin: false },
    isError: false,
  }
}

const payee = (code: string, name: string) => ({ code, name_bn: name, name_en: name })
const inv = (over: Record<string, unknown> = {}) => ({
  id: 'i1',
  invoice_no: 'INV-2026-000001',
  application_id: 'a1',
  application_no: 'APP-2026-000007',
  payer: { id: 'p1', name_bn: 'সুমি আক্তার', name_en: 'SUMI AKTER' },
  kind: 'APPLICATION',
  status: 'UNPAID',
  total: '1150.00',
  balance: '1150.00',
  is_overdue: false,
  can_mock_pay: false,
  payee: payee('DSCC', 'DSCC'),
  lines: [],
  ...over,
})
const PAYEES = {
  payees: [
    { code: 'DSCC', name_bn: 'ডিএসসিসি', name_en: 'DSCC', bin: '', may_record: true },
    { code: 'GOB_TREASURY', name_bn: 'কোষাগার', name_en: 'Treasury', bin: '', may_record: false },
  ],
}
const payment = {
  id: 'pay1',
  payment_no: 'PAY-2026-000001',
  invoice_id: 'i1',
  invoice_no: 'INV-2026-000001',
  amount: '1150.00',
  status: 'SUCCESS',
  receipt: { id: 'r1', receipt_no: 'RCP-2026-000001' },
}

beforeEach(() => mocks.apiFetch.mockReset())

describe('Counter payment search (X2.3)', () => {
  it('finds a part-paid invoice by mobile and asks only for open invoices', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(
        url === '/finance/payees/'
          ? PAYEES
          : { count: 1, results: [inv({ status: 'PARTIAL', balance: '400.00' })] },
      ),
    )
    renderWithProviders(<CounterPaymentPage />)
    await userEvent.type(screen.getByRole('textbox', { name: finance.counter.find }), '01811223344')
    const row = await screen.findByRole('button', { name: /INV-2026-000001/ })
    expect(row).toHaveTextContent(finance.invoice.status.PARTIAL)
    expect(row).toHaveTextContent('APP-2026-000007')
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      expect.stringMatching(/\/finance\/invoices\/\?.*search=01811223344/),
    )
    expect(mocks.apiFetch).toHaveBeenCalledWith(expect.stringMatching(/status=OPEN/))
    // the open invoice still says who pays and for which request (by-hand walk of W17)
    await userEvent.click(row)
    const payer = await screen.findByTestId('counter-payer')
    expect(payer).toHaveTextContent('সুমি আক্তার')
    expect(payer).toHaveTextContent('APP-2026-000007')
  })

  it('sends a NID in a POST body, never in a URL', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url === '/finance/payees/' ? PAYEES : [inv()]),
    )
    renderWithProviders(<CounterPaymentPage />)
    await userEvent.type(
      screen.getByRole('textbox', { name: finance.counter.find }),
      '1234567890123',
    )
    await userEvent.click(screen.getByRole('button', { name: finance.counter.searchNid }))
    expect(await screen.findByRole('button', { name: /INV-2026-000001/ })).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/invoices/search/', {
      method: 'POST',
      body: { nid: '1234567890123', status: 'OPEN' },
    })
    const urls = mocks.apiFetch.mock.calls.map((c) => String(c[0]))
    expect(urls.some((u) => u.includes('1234567890123'))).toBe(false) // in no URL, no cache key
  })
})

describe('ApplicationPaymentsPanel (X2.3)', () => {
  const rows = [
    inv({ id: 'i1', invoice_no: 'INV-1', kind: 'APPLICATION' }),
    inv({
      id: 'i2',
      invoice_no: 'INV-2',
      kind: 'FITNESS',
      status: 'PARTIAL',
      balance: '300.00',
      payee: payee('GOB_TREASURY', 'Treasury'),
    }),
    inv({ id: 'i3', invoice_no: 'INV-3', status: 'PAID', balance: '0.00' }),
  ]
  const serve = (path: string, init?: { method?: string }) => {
    const url = String(path ?? '')
    if (url === '/finance/payees/') return Promise.resolve(PAYEES)
    if (url.startsWith('/finance/payments/counter/') && init?.method === 'POST')
      return Promise.resolve(payment)
    if (url.startsWith('/finance/payments/?'))
      return Promise.resolve({ count: 1, results: [{ ...payment, invoice_id: 'i3' }] })
    return Promise.resolve({ count: rows.length, results: rows })
  }

  it('lists every stage with its status and lets an operator record the payment', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation(serve)
    renderWithProviders(<ApplicationPaymentsPanel applicationId="a1" />)
    expect(await screen.findByTestId('pay-i1')).toBeInTheDocument()
    expect(mocks.apiFetch).toHaveBeenCalledWith(expect.stringContaining('application=a1'))
    expect(
      within(screen.getByTestId('pay-i1')).getByText(finance.invoice.status.UNPAID),
    ).toBeVisible()
    expect(
      within(screen.getByTestId('pay-i2')).getByText(finance.invoice.status.PARTIAL),
    ).toBeVisible()
    expect(
      within(screen.getByTestId('pay-i3')).getByText(finance.invoice.status.PAID),
    ).toBeVisible()
    // the treasury's fee is not this operator's: its button is disabled, the DSCC one is not
    expect(
      within(screen.getByTestId('pay-i2')).getByRole('button', { name: finance.panel.record }),
    ).toBeDisabled()
    await userEvent.click(
      within(screen.getByTestId('pay-i1')).getByRole('button', { name: finance.panel.record }),
    )
    await userEvent.click(screen.getByRole('button', { name: finance.counter.take }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/finance/payments/counter/',
        expect.objectContaining({
          method: 'POST',
          body: { invoice_id: 'i1', amount: '1150.00', reference: '' },
        }),
      ),
    )
    expect(await screen.findByText(finance.counter.paid)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /RCP-2026-000001/ })).toBeInTheDocument()
  })

  it('prints the receipts of a paid invoice', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation(serve)
    renderWithProviders(<ApplicationPaymentsPanel applicationId="a1" />)
    await userEvent.click(
      await within(await screen.findByTestId('pay-i3')).findByRole('button', {
        name: finance.panel.receipts,
      }),
    )
    expect(await screen.findByRole('button', { name: /RCP-2026-000001/ })).toBeInTheDocument()
  })

  it('shows nothing to a user without the revenue page and no record button without the permission', async () => {
    as(['application.view'])
    mocks.apiFetch.mockImplementation(serve)
    const first = renderWithProviders(<ApplicationPaymentsPanel applicationId="a1" />)
    expect(first.container).toBeEmptyDOMElement()
    first.unmount()
    as(['page.revenue'])
    renderWithProviders(<ApplicationPaymentsPanel applicationId="a1" />)
    expect(await screen.findByTestId('pay-i1')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: finance.panel.record })).toBeNull()
  })
})
