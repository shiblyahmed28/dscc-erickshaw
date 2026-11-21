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
  kind: InvoiceKind
  status: InvoiceStatus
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
  status: CycleStatus
  period_start: string
  period_end: string
  due_on: string | null
  invoice_no: string | null
  invoice_status: InvoiceStatus | null
}

export interface DuesBlockData {
  registration_id: string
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
