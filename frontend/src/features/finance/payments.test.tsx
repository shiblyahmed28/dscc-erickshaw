import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import finance from '@/locales/bn/finance.json'
import { renderWithProviders } from '@/test/utils'
import CounterPaymentPage from './pages/CounterPaymentPage'
import PayInvoicePage from './pages/PayInvoicePage'
import PaymentReturnPage from './pages/PaymentReturnPage'
import PaymentsPage from './pages/PaymentsPage'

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

const invoice = {
  id: 'inv1',
  invoice_no: 'INV-2026-000001',
  kind: 'MANUAL',
  status: 'UNPAID',
  balance: '1150.00',
  total: '1150.00',
  is_overdue: false,
  due_date: '2026-12-01',
  can_mock_pay: true,
  mushak_serial: null,
}

const payment = (over: Record<string, unknown> = {}) => ({
  id: 'p1',
  payment_no: 'PAY-2026-000001',
  invoice_id: 'inv1',
  invoice_no: 'INV-2026-000001',
  payer: { bn: 'রহিম', en: 'Rahim' },
  channel: 'BKASH',
  amount: '1150.00',
  currency: 'BDT',
  status: 'SUCCESS',
  gateway_txn_id: 'TXN1',
  reference: '',
  paid_at: '2026-11-24T10:00:00+06:00',
  failure_code: '',
  failure_reason: '',
  bank_name: '',
  bank_branch: '',
  slip_no: '',
  slip_date: null,
  verified_at: null,
  reversed_at: null,
  reverse_reason: '',
  created_at: '2026-11-24T10:00:00+06:00',
  receipt: { id: 'r1', receipt_no: 'RCP-2026-000001' },
  raw: null,
  ...over,
})

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.revenue'])
})

describe('Citizen Pay page', () => {
  function serve(online: string[]) {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/citizen/dues/') return Promise.resolve({ summary: {}, items: [invoice] })
      if (url === '/citizen/pay/channels/')
        return Promise.resolve({ online, bank_deposit: true, mock: true })
      if (init?.method === 'POST' && url.endsWith('/pay/'))
        return Promise.resolve({ payment_no: 'PAY-1', redirect_url: 'http://x/checkout/' })
      return Promise.resolve({})
    })
  }
  const page = () =>
    renderWithProviders(
      <Routes>
        <Route path="/dues/:invoiceId/pay" element={<PayInvoicePage />} />
      </Routes>,
      { route: '/dues/inv1/pay' },
    )

  it('offers only the enabled channels and starts the chosen one', async () => {
    serve(['BKASH', 'NAGAD'])
    const assign = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign })
    page()
    expect(await screen.findByRole('button', { name: 'বিকাশ' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'নগদ' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /রকেট/ })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'বিকাশ' }))
    await waitFor(() => expect(assign).toHaveBeenCalledWith('http://x/checkout/'))
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      '/citizen/invoices/inv1/pay/',
      expect.objectContaining({ method: 'POST', body: { channel: 'BKASH' } }),
    )
    vi.unstubAllGlobals()
  })

  it('says so when no online channel is available and still offers the bank slip', async () => {
    serve([])
    page()
    expect(await screen.findByText(finance.pay.noChannel)).toBeInTheDocument()
    expect(screen.getByText(finance.pay.bank.title)).toBeInTheDocument()
  })
})

describe('Payment return page', () => {
  const show = (status: string, receipt: string | null = null) => {
    mocks.apiFetch.mockResolvedValue({
      payment_no: 'PAY-1',
      invoice_no: 'INV-1',
      channel: 'BKASH',
      amount: '1150.00',
      currency: 'BDT',
      status,
      paid_at: null,
      failure_code: '',
      instructions: '',
      created_at: '2026-11-24T10:00:00+06:00',
      receipt_id: receipt,
    })
    renderWithProviders(<PaymentReturnPage />, { route: '/payments/return?payment=PAY-1' })
  }

  it.each([
    ['SUCCESS', finance.pay.return.SUCCESS.title],
    ['PENDING', finance.pay.return.PENDING.title],
    ['FAILED', finance.pay.return.FAILED.title],
    ['CANCELLED', finance.pay.return.CANCELLED.title],
  ])('shows a friendly state for %s', async (status, title) => {
    show(status, status === 'SUCCESS' ? 'r1' : null)
    expect(await screen.findByRole('heading', { name: title })).toBeInTheDocument()
    expect(screen.queryByText(finance.pay.receipt) !== null).toBe(status === 'SUCCESS')
  })

  it('keeps telling the payer not to pay again while it is undecided', async () => {
    show('PENDING')
    expect(await screen.findByText(finance.pay.return.waiting)).toBeInTheDocument()
  })
})

describe('Payments list', () => {
  it('shows actions by permission: requery, verify slip, reverse, raw data', async () => {
    as(['page.revenue', 'payment.record_counter', 'reconciliation.manage', 'payment.reverse'])
    mocks.apiFetch.mockResolvedValue({
      count: 3,
      results: [
        payment({ id: 'a', payment_no: 'PAY-A', status: 'PENDING', receipt: null }),
        payment({
          id: 'b',
          payment_no: 'PAY-B',
          channel: 'BANK',
          status: 'PENDING',
          bank_name: 'Sonali',
          slip_no: 'S-1',
          receipt: null,
        }),
        payment({ id: 'c', payment_no: 'PAY-C', raw: { request: {}, response: { ok: 1 } } }),
      ],
    })
    renderWithProviders(<PaymentsPage />)
    expect(await screen.findByText('PAY-A')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: finance.payments.requery })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: finance.payments.approve })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: finance.payments.reverse })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: finance.payments.raw })).toBeInTheDocument()
  })

  it('hides the sensitive actions from a reader', async () => {
    mocks.apiFetch.mockResolvedValue({ count: 1, results: [payment()] })
    renderWithProviders(<PaymentsPage />)
    expect(await screen.findByText('PAY-2026-000001')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: finance.payments.reverse })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: finance.payments.approve })).not.toBeInTheDocument()
  })

  it('reversing needs a reason and sends it', async () => {
    as(['page.revenue', 'payment.reverse'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      Promise.resolve(
        init?.method === 'POST'
          ? payment({ status: 'REVERSED' })
          : { count: 1, results: [payment()] },
      ),
    )
    renderWithProviders(<PaymentsPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.payments.reverse }))
    const dialog = await screen.findByRole('dialog')
    const confirm = dialog.querySelectorAll('button')
    const confirmBtn = Array.from(confirm).find((b) => b.textContent === finance.payments.reverse)
    expect(confirmBtn).toBeDisabled()
    await userEvent.type(screen.getByRole('textbox'), 'দুইবার কাটা গেছে')
    await userEvent.click(confirmBtn as HTMLElement)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/payments/p1/reverse/', {
        method: 'POST',
        body: { reason: 'দুইবার কাটা গেছে' },
      }),
    )
  })
})

describe('Counter payment', () => {
  it('finds an invoice, takes the exact balance and offers the receipt', async () => {
    as(['page.revenue', 'payment.record_counter'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve(payment({ channel: 'COUNTER' }))
      return Promise.resolve({ count: 1, results: [invoice] })
    })
    renderWithProviders(<CounterPaymentPage />)
    await userEvent.type(screen.getByRole('textbox', { name: finance.counter.find }), 'INV-2026')
    await userEvent.click(await screen.findByRole('button', { name: /INV-2026-000001/ }))
    await userEvent.click(screen.getByRole('button', { name: finance.counter.take }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/finance/payments/counter/',
        expect.objectContaining({
          method: 'POST',
          body: { invoice_id: 'inv1', amount: '1150.00', reference: '' },
        }),
      ),
    )
    expect(await screen.findByText(finance.counter.paid)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /RCP-2026-000001/ })).toBeInTheDocument()
  })
})
