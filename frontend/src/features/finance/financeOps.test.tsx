import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import finance from '@/locales/bn/finance.json'
import { renderWithProviders } from '@/test/utils'
import CounterDayPage from './pages/CounterDayPage'
import ReconciliationPage from './pages/ReconciliationPage'
import RefundsPage from './pages/RefundsPage'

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

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as(['page.revenue'])
})

const REFUND = (over: Record<string, unknown> = {}) => ({
  id: 'r1',
  refund_no: 'REF-2026-000001',
  status: 'REQUESTED',
  payment_no: 'PAY-2026-000001',
  invoice_no: 'INV-2026-000001',
  payee: 'DSCC',
  channel: 'BKASH',
  amount: '4600.00',
  base_amount: '4000.00',
  vat_amount: '600.00',
  tax_amount: '0.00',
  reason: 'wrong fee',
  decision_note: '',
  payout_method: '',
  payout_ref: '',
  requested_at: '2026-11-26T10:00:00+06:00',
  ...over,
})

describe('Refunds page', () => {
  it('shows the VAT parts, and only an administrator sees approve and deny', async () => {
    mocks.apiFetch.mockResolvedValue({ results: [REFUND()] })
    renderWithProviders(<RefundsPage />)
    expect(await screen.findByText('REF-2026-000001')).toBeInTheDocument()
    expect(screen.getByText(/ভ্যাট/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: finance.refunds.approve })).not.toBeInTheDocument()
  })

  it('approves, and a denial needs its reason', async () => {
    as(['page.revenue', 'finance.refund_decide'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      init?.method === 'POST'
        ? Promise.resolve(REFUND({ status: 'APPROVED' }))
        : Promise.resolve({ results: [REFUND()] }),
    )
    renderWithProviders(<RefundsPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.refunds.approve }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/refunds/r1/decide/', {
        method: 'POST',
        body: { approve: true, note: '' },
      }),
    )
    await userEvent.click(screen.getByRole('button', { name: finance.refunds.deny }))
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
  })

  it('records a payout of an approved refund with a method and a reference', async () => {
    as(['page.revenue', 'reconciliation.manage'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      init?.method === 'POST'
        ? Promise.resolve(REFUND({ status: 'PAID_OUT' }))
        : Promise.resolve({ results: [REFUND({ status: 'APPROVED' })] }),
    )
    renderWithProviders(<RefundsPage />)
    const button = await screen.findByRole('button', { name: finance.refunds.recordPayout })
    expect(button).toBeDisabled() // no reference yet
    await userEvent.type(screen.getByLabelText(finance.refunds.reference), 'TRX-1')
    await userEvent.click(button)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/refunds/r1/payout/', {
        method: 'POST',
        body: { method: 'BANK_TRANSFER', reference: 'TRX-1' },
      }),
    )
  })
})

describe('Reconciliation page', () => {
  const batch = {
    id: 'b1',
    channel: 'BKASH',
    statement_date: '2026-11-26',
    status: 'OPEN',
    line_count: 4,
    counts: { MATCHED: 2, AMOUNT_MISMATCH: 1, MISSING_IN_SYSTEM: 1 },
    unresolved: 2,
  }
  const detail = {
    ...batch,
    lines: [
      {
        id: 'l1',
        row_no: 1,
        txn_id: 'T1',
        amount: '9200.00',
        reference: '',
        status: 'MATCHED',
        payment_no: 'PAY-1',
        payment_id: 'p1',
        resolution: 'NONE',
        note: '',
      },
      {
        id: 'l2',
        row_no: 2,
        txn_id: 'LOST',
        amount: '250.00',
        reference: '',
        status: 'MISSING_IN_SYSTEM',
        payment_no: null,
        payment_id: null,
        resolution: 'NONE',
        note: '',
      },
    ],
  }

  it('lists the batches with their counts and opens the exception lines', async () => {
    as(['reconciliation.manage'])
    mocks.apiFetch.mockImplementation((url: string) =>
      url.endsWith('/b1/') ? Promise.resolve(detail) : Promise.resolve({ results: [batch] }),
    )
    renderWithProviders(<ReconciliationPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.recon.show }))
    expect(await screen.findAllByTestId('recon-line')).toHaveLength(2)
    // only the unresolved exception has an explain action, and it needs a note first
    const explain = screen.getByRole('button', { name: finance.recon.explain })
    expect(explain).toBeDisabled()
    await userEvent.type(screen.getByLabelText(finance.recon.note), 'settles tomorrow')
    mocks.apiFetch.mockResolvedValue({ line: detail.lines[1], batch })
    await userEvent.click(explain)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/reconciliations/lines/l2/resolve/', {
        method: 'POST',
        body: { action: 'explain', payment_no: undefined, note: 'settles tomorrow' },
      }),
    )
  })

  it("names another payee's payment and leaves nothing to explain about it", async () => {
    as(['reconciliation.manage'])
    const theirs = { ...detail, lines: [{ ...detail.lines[1], status: 'OTHER_PAYEE' }] }
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url.endsWith('/b1/') ? theirs : { count: 1, results: [batch] }),
    )
    renderWithProviders(<ReconciliationPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.recon.show }))
    expect(await screen.findByTestId('recon-line')).toHaveTextContent(
      finance.recon.line.OTHER_PAYEE,
    )
    expect(screen.queryByRole('button', { name: finance.recon.explain })).toBeNull()
  })

  it('shows our amount beside a different one and links a line by payment number (B-120)', async () => {
    as(['reconciliation.manage'])
    const odd = {
      ...detail,
      lines: [
        {
          ...detail.lines[1],
          status: 'AMOUNT_MISMATCH',
          payment_no: 'PAY-9',
          payment_amount: '5000.00',
        },
      ],
    }
    mocks.apiFetch.mockImplementation((url: string) =>
      Promise.resolve(url.endsWith('/b1/') ? odd : { count: 1, results: [batch] }),
    )
    renderWithProviders(<ReconciliationPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.recon.show }))
    expect(await screen.findByTestId('recon-line')).toHaveTextContent('৫,০০০')
    await userEvent.type(screen.getByLabelText(finance.recon.note), 'bank fee')
    await userEvent.type(screen.getByLabelText(finance.recon.paymentNo), 'PAY-9')
    await userEvent.click(screen.getByRole('button', { name: finance.recon.link }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/reconciliations/lines/l2/resolve/', {
        method: 'POST',
        body: { action: 'link', payment_no: 'PAY-9', note: 'bank fee' },
      }),
    )
  })

  it('sends the chosen channel, date and the file text to the import', async () => {
    as(['reconciliation.manage'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      init?.method === 'POST' ? Promise.resolve(batch) : Promise.resolve({ results: [] }),
    )
    renderWithProviders(<ReconciliationPage />)
    const file = new File(['txn_id,amount,date,reference\nT1,10,2026-11-26,x\n'], 's.csv', {
      type: 'text/csv',
    })
    await userEvent.upload(await screen.findByLabelText(finance.recon.file), file)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith(
        '/finance/reconciliations/',
        expect.objectContaining({
          method: 'POST',
          body: expect.objectContaining({
            channel: 'BKASH',
            csv: expect.stringContaining('T1,10'),
          }),
        }),
      ),
    )
  })
})

describe('Counter day page', () => {
  const day = (over: Record<string, unknown> = {}) => ({
    id: 'd1',
    operator: { id: 'u1', name: 'রহিম' },
    day: '2026-11-26',
    status: 'OPEN',
    cash_system: '9200.00',
    cash_counted: null,
    difference: '0.00',
    totals: { DSCC: { COUNTER: '9200.00' } },
    note: '',
    ...over,
  })

  it('needs a note when the counted cash differs, then closes the day', async () => {
    as(['payment.record_counter'])
    mocks.apiFetch.mockImplementation((_url: string, init?: { method?: string }) =>
      init?.method === 'POST' ? Promise.resolve(day({ status: 'CLOSED' })) : Promise.resolve(day()),
    )
    renderWithProviders(<CounterDayPage />)
    await userEvent.type(await screen.findByLabelText(finance.day.counted), '9100')
    const close = screen.getByRole('button', { name: finance.day.close })
    expect(close).toBeDisabled() // 100 short and no note
    expect(screen.getByRole('status')).toBeInTheDocument()
    await userEvent.type(
      screen.getByLabelText(new RegExp(finance.day.note.slice(0, 6))),
      'change given',
    )
    expect(close).toBeEnabled()
    await userEvent.click(close)
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/counter-days/close/', {
        method: 'POST',
        body: { cash_counted: '9100', note: 'change given' },
      }),
    )
  })

  it('a supervisor sees the closed days of others and verifies one', async () => {
    as(['payment.record_counter', 'reconciliation.manage'])
    const other = day({
      id: 'd2',
      operator: { id: 'u2', name: 'করিম' },
      status: 'CLOSED',
      difference: '-100.00',
      note: 'short',
    })
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
      if (init?.method === 'POST') return Promise.resolve({ ...other, status: 'VERIFIED' })
      if (url.includes('status=CLOSED')) return Promise.resolve({ results: [other] })
      return Promise.resolve(day())
    })
    renderWithProviders(<CounterDayPage />)
    await userEvent.click(await screen.findByRole('button', { name: finance.day.verify }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/counter-days/d2/verify/', {
        method: 'POST',
      }),
    )
  })

  it('a closed day shows what was counted and offers no close button', async () => {
    as(['payment.record_counter'])
    mocks.apiFetch.mockResolvedValue(day({ status: 'CLOSED', cash_counted: '9200.00' }))
    renderWithProviders(<CounterDayPage />)
    expect(
      (await screen.findAllByText(new RegExp(finance.day.status.CLOSED))).length,
    ).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: finance.day.close })).not.toBeInTheDocument()
  })
})
