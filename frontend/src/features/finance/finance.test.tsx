import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '@/test/utils'
import { CycleTimeline } from './components/CycleTimeline'
import { DuesBlock } from './components/DuesBlock'
import { FeePanel } from './components/FeePanel'
import CitizenDuesPage from './pages/CitizenDuesPage'
import RevenuePage from './pages/RevenuePage'
import type { CycleBox, Invoice } from './types'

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

const invoice = (over: Partial<Invoice> = {}): Invoice => ({
  id: 'inv1',
  invoice_no: 'INV-2026-000007',
  payee: {
    code: 'DSCC',
    name_bn: 'ঢাকা দক্ষিণ সিটি কর্পোরেশন',
    name_en: 'Dhaka South City Corporation',
  },
  kind: 'RENEWAL',
  status: 'UNPAID',
  subtotal: '5000.00',
  vat_total: '0.00',
  tax_total: '0.00',
  show_tax: false,
  penalty: '0.00',
  discount: '0.00',
  payer: { id: 'p1', name_bn: 'রহিম', name_en: 'Rahim' },
  registration_id: 'r1',
  registration_no: 'DSCC-ER-2026-000001',
  application_id: null,
  application_no: null,
  issue_date: '2027-09-21',
  due_date: '2027-11-20',
  total: '5000.00',
  paid_total: '0.00',
  balance: '5000.00',
  paid_channel: '',
  paid_ref: '',
  cancel_reason: '',
  note: '',
  is_overdue: false,
  mushak_serial: null,
  can_mock_pay: true,
  lines: [
    {
      code: 'RENEW_4P',
      description_bn: 'বার্ষিক নবায়ন (৪ যাত্রী)',
      description_en: 'Renewal, 4 passengers',
      quantity: 1,
      unit_amount: '5000.00',
      line_total: '5000.00',
    },
  ],
  ...over,
})

const row = {
  registration_id: 'r1',
  registration_no: 'DSCC-ER-2026-000001',
  vehicle_id: 'v1',
  plate_no_bn: 'ঢাকা দক্ষিণ-গ-০০০১',
  plate_no_en: 'Dhaka South-GA-0001',
  zone_code: 'Z1',
  owner_name_bn: 'রহিম উদ্দিন',
  owner_name_en: 'Rahim Uddin',
  capacity: 4,
  arrears: '5000.00',
  overdue: true,
  due_soon: false,
  next_due_on: null,
}

beforeEach(() => {
  mocks.apiFetch.mockReset()
  as([])
})

describe('CycleTimeline', () => {
  it('shows twelve boxes: statuses in words, the rest as later', () => {
    const cycles: CycleBox[] = [
      {
        id: 'c1',
        cycle_no: 1,
        status: 'COMPLIANT',
        period_start: '2026-11-20',
        period_end: '2027-11-19',
        due_on: null,
        invoice_no: null,
        invoice_status: null,
      },
      {
        id: 'c2',
        cycle_no: 2,
        status: 'OVERDUE',
        period_start: '2027-11-20',
        period_end: '2028-11-19',
        due_on: '2027-11-20',
        invoice_no: 'INV-1',
        invoice_status: 'UNPAID',
      },
    ]
    renderWithProviders(<CycleTimeline cycles={cycles} />)
    const list = screen.getByRole('list', { name: 'বার্ষিক বছর' })
    const items = within(list).getAllByRole('listitem')
    expect(items).toHaveLength(12)
    expect(items[0]).toHaveAttribute('data-status', 'COMPLIANT')
    expect(items[1]).toHaveTextContent('মেয়াদোত্তীর্ণ')
    expect(items[2]).toHaveAttribute('data-status', 'FUTURE')
    expect(items[2]).toHaveTextContent('পরে')
  })
})

describe('DuesBlock', () => {
  it('says there are no dues when the vehicle has no registration', () => {
    renderWithProviders(<DuesBlock dues={null} />)
    expect(screen.getByText('কোনো বকেয়া নথিভুক্ত নেই।')).toBeInTheDocument()
  })

  it('shows arrears, open invoices and the cycles', () => {
    renderWithProviders(
      <DuesBlock
        dues={{
          registration_id: 'r1',
          arrears: '5000.00',
          invoices: [
            {
              id: 'i1',
              invoice_no: 'INV-2026-000007',
              kind: 'RENEWAL',
              total: '5000.00',
              balance: '5000.00',
              due_date: '2027-11-20',
              status: 'UNPAID',
            },
          ],
          cycles: [],
        }}
      />,
    )
    expect(screen.getAllByText('৳ ৫,০০০')).toHaveLength(2) // arrears and the invoice balance
    expect(screen.getByText('INV-2026-000007')).toBeInTheDocument()
    expect(screen.getByText('বার্ষিক নবায়ন ফি')).toBeInTheDocument()
  })
})

describe('FeePanel', () => {
  const fee = {
    invoice_id: 'inv1',
    invoice_no: 'INV-2026-000009',
    status: 'UNPAID' as const,
    total: '1000.00',
    blocks_completion: true,
  }

  it('renders nothing without a fee', () => {
    const { container } = renderWithProviders(<FeePanel fee={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('tells the inspector to pay first and pays on request', async () => {
    as(['inspection.record'])
    mocks.apiFetch.mockResolvedValue(invoice({ status: 'PAID' }))
    const user = userEvent.setup()
    renderWithProviders(<FeePanel fee={fee} />)
    expect(screen.getByRole('status')).toHaveTextContent('পরিদর্শন সম্পন্ন করার আগে ফি পরিশোধ করুন।')
    await user.click(screen.getByRole('button', { name: 'পরিশোধ (পরীক্ষামূলক)' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/invoices/inv1/mock-pay/', {
        method: 'POST',
      }),
    )
  })

  it('offers no pay button to someone who may not pay', () => {
    as(['page.revenue'])
    renderWithProviders(<FeePanel fee={fee} />)
    expect(screen.queryByRole('button', { name: 'পরিশোধ (পরীক্ষামূলক)' })).not.toBeInTheDocument()
  })
})

function revenueApi(over: Record<string, unknown> = {}) {
  mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url.split('?')[0]}`
    if (key in over) return Promise.resolve(over[key])
    if (key === 'GET /compliance/dues/summary/')
      return Promise.resolve({
        overdue: { count: 1, arrears: '5000.00' },
        due_soon: { count: 0, arrears: '0.00' },
        all: { count: 1, arrears: '5000.00' },
      })
    if (key === 'GET /compliance/dues/')
      return Promise.resolve({ count: 1, next: null, previous: null, results: [row] })
    if (key === 'GET /finance/invoices/')
      return Promise.resolve({ count: 1, next: null, previous: null, results: [invoice()] })
    if (key === 'GET /geo/op-zones/') return Promise.resolve([])
    return Promise.resolve({})
  })
}

describe('RevenuePage', () => {
  it('lists the overdue vehicles with arrears and the tiles', async () => {
    as(['page.revenue'])
    revenueApi()
    renderWithProviders(<RevenuePage />)
    const list = await screen.findByRole('list', { name: 'মেয়াদোত্তীর্ণ' })
    expect(within(list).getByText('ঢাকা দক্ষিণ-গ-০০০১')).toBeInTheDocument()
    expect(within(list).getByText('৳ ৫,০০০')).toBeInTheDocument()
    expect(screen.getAllByText('৳ ৫,০০০').length).toBeGreaterThanOrEqual(2) // tile + row
  })

  it('switches to the invoices tab; a counter can pay, only finance can cancel', async () => {
    as(['page.revenue', 'payment.record_counter'])
    revenueApi({ 'POST /finance/invoices/inv1/mock-pay/': invoice({ status: 'PAID' }) })
    const user = userEvent.setup()
    renderWithProviders(<RevenuePage />)
    await user.click(await screen.findByRole('tab', { name: 'সব চালান' }))
    const list = await screen.findByRole('list', { name: 'সব চালান' })
    expect(within(list).getByText('INV-2026-000007')).toBeInTheDocument()
    expect(within(list).queryByRole('button', { name: 'চালান বাতিল' })).not.toBeInTheDocument()
    await user.click(within(list).getByRole('button', { name: 'পরিশোধ (পরীক্ষামূলক)' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/invoices/inv1/mock-pay/', {
        method: 'POST',
      }),
    )
  })

  it('cancelling needs a reason', async () => {
    as(['page.revenue', 'invoice.cancel'])
    revenueApi({ 'POST /finance/invoices/inv1/cancel/': invoice({ status: 'CANCELLED' }) })
    const user = userEvent.setup()
    renderWithProviders(<RevenuePage />)
    await user.click(await screen.findByRole('tab', { name: 'সব চালান' }))
    await user.click(await screen.findByRole('button', { name: 'চালান বাতিল' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('button', { name: 'চালান বাতিল' })).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'raised by mistake')
    await user.click(within(dialog).getByRole('button', { name: 'চালান বাতিল' }))
    await waitFor(() =>
      expect(mocks.apiFetch).toHaveBeenCalledWith('/finance/invoices/inv1/cancel/', {
        method: 'POST',
        body: { reason: 'raised by mistake' },
      }),
    )
  })

  it('shows an empty state when nothing is overdue', async () => {
    as(['page.revenue'])
    revenueApi({ 'GET /compliance/dues/': { count: 0, next: null, previous: null, results: [] } })
    renderWithProviders(<RevenuePage />)
    expect(await screen.findByText('কোনো মেয়াদোত্তীর্ণ গাড়ি নেই।')).toBeInTheDocument()
  })
})

describe('Citizen dues', () => {
  it('shows the total owed and links each open invoice to the Pay page (P4.2)', async () => {
    mocks.apiFetch.mockImplementation((url: string, init?: { method?: string }) =>
      Promise.resolve(
        init?.method === 'POST'
          ? invoice({ status: 'PAID' })
          : url === '/citizen/dues/'
            ? {
                summary: {
                  open_count: 1,
                  open_total: '5000.00',
                  overdue_count: 0,
                  overdue_total: '0.00',
                },
                items: [invoice()],
              }
            : {},
      ),
    )
    renderWithProviders(<CitizenDuesPage />)
    expect(await screen.findByLabelText('মোট বকেয়া')).toHaveTextContent('৳ ৫,০০০')
    const pay = screen.getByRole('link', { name: 'পরিশোধ করুন' })
    expect(pay).toHaveAttribute('href', '/dues/inv1/pay')
    expect(mocks.apiFetch).not.toHaveBeenCalledWith(
      expect.stringContaining('mock-pay'),
      expect.anything(),
    )
  })

  it('says so when nothing is owed', async () => {
    mocks.apiFetch.mockResolvedValue({
      summary: { open_count: 0, open_total: '0.00', overdue_count: 0, overdue_total: '0.00' },
      items: [],
    })
    renderWithProviders(<CitizenDuesPage />)
    expect(await screen.findByText('আপনার কোনো বকেয়া নেই।')).toBeInTheDocument()
  })

  it('a slip that waits has no pay button, and live payments show no test-mode notice', async () => {
    mocks.apiFetch.mockResolvedValue({
      summary: { open_count: 1, open_total: '5000.00', overdue_count: 0, overdue_total: '0.00' },
      items: [{ ...invoice(), slip_pending: true, can_mock_pay: false }],
    })
    renderWithProviders(<CitizenDuesPage />)
    expect(await screen.findByText(/আবার পরিশোধ করতে হবে না/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'পরিশোধ করুন' })).toBeNull()
    expect(screen.queryByText(/পরীক্ষামূলক/)).toBeNull()
  })
})
