export type InvoiceStatus = 'UNPAID' | 'PARTIAL' | 'PAID' | 'CANCELLED' | 'REFUNDED'
export type InvoiceKind = 'APPLICATION' | 'FITNESS' | 'RENEWAL' | 'REQUEST' | 'MANUAL' | 'FINE'
export type CycleStatus = 'UPCOMING' | 'OPEN' | 'COMPLIANT' | 'OVERDUE' | 'WAIVED'
export type DuesTab = 'overdue' | 'due_soon' | 'all'

export interface InvoiceLine {
  code: string
  description_bn: string
  description_en: string
  quantity: number
  unit_amount: string
  line_total: string
}

export interface Invoice {
  id: string
  invoice_no: string
  payee: { code: string; name_bn: string; name_en: string }
  kind: InvoiceKind
  status: InvoiceStatus
  subtotal: string
  vat_total: string
  tax_total: string
  show_tax: boolean
  penalty: string
  discount: string
  payer: { id: string; name_bn: string; name_en: string } | null
  registration_id: string | null
  registration_no: string | null
  application_id: string | null
  application_no: string | null
  issue_date: string
  due_date: string
  total: string
  paid_total: string
  balance: string
  paid_channel: string
  paid_ref: string
  cancel_reason: string
  note: string
  is_overdue: boolean
  can_mock_pay: boolean
  mushak_serial: string | null
  /** citizen's own dues only: a bank slip was sent and waits to be verified */
  slip_pending?: boolean
  /** citizen's own dues only: an online payment waits for the provider's answer */
  payment_pending?: boolean
  lines: InvoiceLine[]
}

export interface Paged<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface DuesRow {
  registration_id: string
  registration_no: string
  vehicle_id: string
  plate_no_bn: string
  plate_no_en: string
  zone_code: string
  owner_name_bn: string
  owner_name_en: string
  capacity: number
  arrears: string
  overdue: boolean
  due_soon: boolean
  next_due_on: string | null
}

export type DuesSummary = Record<DuesTab, { count: number; arrears: string }>

export interface DuesFilters {
  tab: DuesTab
  zone: string
  capacity: string
  search: string
  page: number
}

export interface CycleBox {
  id: string
  cycle_no: number
  /** The renewal request number of this year (``REN-…``), once the year has opened. */
  request_no?: string
  status: CycleStatus
  period_start: string
  period_end: string
  due_on: string | null
  invoice_no: string | null
  invoice_status: InvoiceStatus | null
}

export interface DuesBlockData {
  registration_id: string
  /** Renewal years of the registration's economic life (rule), for the timeline. */
  years?: number
  arrears: string
  invoices: Array<{
    id: string
    invoice_no: string
    kind: InvoiceKind
    total: string
    balance: string
    due_date: string
    status: InvoiceStatus
  }>
  cycles: CycleBox[]
}

export interface CitizenDues {
  summary: { open_count: number; open_total: string; overdue_count: number; overdue_total: string }
  items: Invoice[]
}

export interface MushakRow {
  id: string
  serial: string
  fiscal_year: string
  issued_at: string
  status: 'ISSUED' | 'CANCELLED'
  cancel_reason: string
  invoice_no: string
  payer_name_bn: string
  payer_name_en: string
  zone_code: string | null
  fees: string[]
  base_amount: string
  vat_amount: string
  tax_amount: string
  total_amount: string
  has_pdf: boolean
}

export interface VatSummary {
  documents: number
  base: string
  vat: string
  tax: string
  total: string
  refund_vat: string
  net_vat: string
  cancelled_documents: number
  cancelled_vat: string
  periods: {
    period: string
    count: number
    base: string
    vat: string
    tax: string
    total: string
  }[]
  by_fee: { code: string; vat: string }[]
}

export interface MushakFilters {
  date_from: string
  date_to: string
  status: string
  search: string
  page: number
}
