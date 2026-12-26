import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import finance from '@/locales/bn/finance.json'
import { cityWords, renderWithProviders } from '@/test/utils'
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
  subtotal: '1000.00',
  vat_total: '150.00',
  tax_total: '0.00',
  show_tax: false,
  penalty: '0.00',
  discount: '0.00',
  paid_total: '0.00',
  payee: {
    code: 'DSCC',
    name_bn: 'ঢাকা দক্ষিণ সিটি কর্পোরেশন',
    name_en: 'Dhaka South City Corporation',
  },
  lines: [
    {
      code: 'REG_2P',
      description_bn: 'নিবন্ধন ফি',
      description_en: 'Registration fee',
      quantity: 1,
      unit_amount: '1000.00',
      line_total: '1150.00',
    },
  ],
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

const BUTTONS = [
  {
    code: 'BKASH',
    name_bn: 'বিকাশ',
    name_en: 'bKash',
    kind: 'WALLET',
    logo: 'bkash',
    mode: 'CHECKOUT',
    sort_order: 10,
  },
  {
    code: 'JANATA',
    name_bn: 'জনতা ব্যাংক',
    name_en: 'Janata Bank',
    kind: 'BANK',
    logo: 'janata',
    mode: 'CHECKOUT',
    sort_order: 30,
  },
  {
    code: 'COUNTER',
    name_bn: 'কাউন্টারে',
    name_en: 'Over the counter',
    kind: 'COUNTER',
    logo: 'counter',
    mode: 'COUNTER',
    sort_order: 100,
  },
  {
    code: 'PAY_ORDER',
    name_bn: 'পে অর্ডার',
    name_en: 'Pay order',
    kind: 'PAY_ORDER',
    logo: 'pay-order',
    mode: 'PAY_ORDER',
    sort_order: 110,
  },
]

describe('Citizen Pay page', () => {
  function serve(channels: typeof BUTTONS) {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/citizen/dues/') return Promise.resolve({ summary: {}, items: [invoice] })
      if (url === '/citizen/pay/channels/')
        return Promise.resolve({
          online: channels.filter((c) => c.mode === 'CHECKOUT').map((c) => c.code),
          channels,
          bank_deposit: true,
          mock: true,
        })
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

  it('shows who is paid, the breakdown and one button per channel, and starts the chosen one', async () => {
    serve(BUTTONS)
    const assign = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign })
    page()
    expect(await screen.findByRole('button', { name: /বিকাশ/ })).toBeInTheDocument()
    expect(screen.getByTestId('payee')).toHaveTextContent('ঢাকা দক্ষিণ সিটি কর্পোরেশন')
    expect(screen.getByText('নিবন্ধন ফি')).toBeInTheDocument()
    expect(screen.getByText(finance.pay.breakdown.vat)).toBeInTheDocument()
    for (const name of [/জনতা ব্যাংক/, /কাউন্টারে/, /পে অর্ডার/])
      expect(screen.getByRole('button', { name })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /জনতা ব্যাংক/ }))
    await waitFor(() => expect(assign).toHaveBeenCalledWith('http://x/checkout/'))
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      '/citizen/invoices/inv1/pay/',
      expect.objectContaining({ method: 'POST', body: { channel: 'JANATA' } }),
    )
    vi.unstubAllGlobals()
  })

  it('explains the counter and the pay order instead of opening a checkout', async () => {
    serve(BUTTONS)
    page()
    await userEvent.click(await screen.findByRole('button', { name: /কাউন্টারে/ }))
    expect(screen.getByRole('status')).toHaveTextContent('INV-2026-000001')
    expect(screen.getByRole('status')).toHaveTextContent('ঢাকা দক্ষিণ সিটি কর্পোরেশন')
    await userEvent.click(screen.getByRole('button', { name: /পে অর্ডার/ }))
    expect(screen.getByRole('status')).toHaveTextContent('পে অর্ডার')
    expect(mocks.apiFetch).not.toHaveBeenCalledWith(
      '/citizen/invoices/inv1/pay/',
      expect.anything(),
    )
  })

  it('a bank slip that waits to be verified is not asked for again, also after a reload', async () => {
    serve(BUTTONS)
    const plain = mocks.apiFetch.getMockImplementation()
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) =>
      url === '/citizen/dues/'
        ? Promise.resolve({ summary: {}, items: [{ ...invoice, slip_pending: true }] })
        : plain?.(url, init),
    )
    page()
    expect(await screen.findByText(finance.pay.bank.waiting)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /বিকাশ/ })).toBeNull()
    expect(screen.queryByLabelText(finance.pay.bank.slipNo)).toBeNull()
  })

  it('mentions an online payment that waits for its answer, and still lets one pay (B-115)', async () => {
    serve(BUTTONS)
    const plain = mocks.apiFetch.getMockImplementation()
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) =>
      url === '/citizen/dues/'
        ? Promise.resolve({ summary: {}, items: [{ ...invoice, payment_pending: true }] })
        : plain?.(url, init),
    )
    page()
    expect(await screen.findByText(finance.pay.onlineWaiting)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /বিকাশ/ })).toBeInTheDocument()
  })

  it('says so when no channel is available and still offers the bank slip', async () => {
    serve([])
    page()
    expect(await screen.findByText(cityWords(finance.pay.noChannel))).toBeInTheDocument()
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
    // a form fee is only the first step: a paid one leads on to the list of what waits
    const next = screen.queryByRole('link', { name: finance.pay.return.next })
    if (status === 'SUCCESS') expect(next).toHaveAttribute('href', '/home')
    else expect(next).toBeNull()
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

    // a slip is marked paid only after the officer confirms the money arrived
    await userEvent.click(screen.getByRole('button', { name: finance.payments.approve }))
    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent('PAY-B')
    expect(mocks.apiFetch.mock.calls.some(([u]) => String(u).includes('verify'))).toBe(false)
    await userEvent.click(within(dialog).getByRole('button', { name: finance.payments.approve }))
    await waitFor(() =>
      expect(mocks.apiFetch.mock.calls.some(([u]) => String(u).includes('verify'))).toBe(true),
    )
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

describe('Ask a refund (F3)', () => {
  const ask = async (amount?: string) => {
    as(['page.revenue', 'payment.record_counter'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      Promise.resolve(init?.method === 'POST' ? {} : { count: 1, results: [payment()] }),
    )
    renderWithProviders(<PaymentsPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.refunds.ask }))
    const dialog = await screen.findByRole('dialog')
    const fields = dialog.querySelectorAll('input, textarea')
    if (amount) await userEvent.type(fields[0] as HTMLElement, amount)
    await userEvent.type(fields[fields.length - 1] as HTMLElement, 'wrong fee')
    const go = Array.from(dialog.querySelectorAll('button')).find(
      (b) => b.textContent === finance.refunds.ask,
    )
    await userEvent.click(go as HTMLElement)
  }

  it('sends the typed part of the payment', async () => {
    await ask('4600')
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/refunds/request/', {
        method: 'POST',
        body: { payment_id: 'p1', reason: 'wrong fee', amount: '4600' },
      }),
    )
  })

  it('leaves the amount out to refund the whole remainder', async () => {
    await ask()
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/refunds/request/', {
        method: 'POST',
        body: { payment_id: 'p1', reason: 'wrong fee' },
      }),
    )
  })
})

const PAYEES = {
  payees: [
    { code: 'DSCC', name_bn: 'ডিএসসিসি', name_en: 'DSCC', bin: '', may_record: true },
    { code: 'GOB_TREASURY', name_bn: 'কোষাগার', name_en: 'Treasury', bin: '', may_record: false },
  ],
}

describe('Counter payment', () => {
  it('finds an invoice, takes the exact balance and offers the receipt', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/finance/payees/') return Promise.resolve(PAYEES)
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

  it('records a pay order with its number, bank, branch and date', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (url === '/finance/payees/') return Promise.resolve(PAYEES)
      if (init?.method === 'POST') return Promise.resolve(payment({ channel: 'PAY_ORDER' }))
      return Promise.resolve({ count: 1, results: [invoice] })
    })
    renderWithProviders(<CounterPaymentPage />)
    await userEvent.type(screen.getByRole('textbox', { name: finance.counter.find }), 'INV-2026')
    await userEvent.click(await screen.findByRole('button', { name: /INV-2026-000001/ }))
    await userEvent.type(screen.getByLabelText(finance.payOrder.orderNo), 'PO-778')
    await userEvent.type(
      screen.getAllByLabelText(finance.payOrder.bank)[0] as HTMLElement,
      'সোনালী ব্যাংক',
    )
    await userEvent.type(
      screen.getAllByLabelText(finance.payOrder.branch)[0] as HTMLElement,
      'গুলশান',
    )
    await userEvent.click(screen.getByRole('button', { name: finance.payOrder.submit }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/finance/payments/pay-order/',
        expect.objectContaining({
          method: 'POST',
          body: expect.objectContaining({
            invoice_id: 'inv1',
            order_no: 'PO-778',
            bank_name: 'সোনালী ব্যাংক',
            bank_branch: 'গুলশান',
            amount: '1150.00',
          }),
        }),
      ),
    )
  })

  it('switches recording off for an invoice of a payee the user does not work for', async () => {
    as(['page.revenue', 'payment.record_counter', 'payment.record_dscc'])
    const treasury = {
      ...invoice,
      payee: { code: 'GOB_TREASURY', name_bn: 'কোষাগার', name_en: 'Treasury' },
    }
    mocks.apiFetch.mockImplementation((url: string) => {
      if (url === '/finance/payees/') return Promise.resolve(PAYEES)
      return Promise.resolve({ count: 1, results: [treasury] })
    })
    renderWithProviders(<CounterPaymentPage />)
    await userEvent.type(screen.getByRole('textbox', { name: finance.counter.find }), 'INV-2026')
    await userEvent.click(await screen.findByRole('button', { name: /INV-2026-000001/ }))
    expect(await screen.findByText(finance.payOrder.notYours)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: finance.counter.take })).toBeDisabled()
    expect(screen.getByRole('button', { name: finance.payOrder.submit })).toBeDisabled()
  })
})
