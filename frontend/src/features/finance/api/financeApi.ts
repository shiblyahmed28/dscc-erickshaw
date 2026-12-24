import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type {
  CitizenDues,
  DuesFilters,
  DuesRow,
  DuesSummary,
  Invoice,
  MushakFilters,
  MushakRow,
  Paged,
  VatSummary,
} from '../types'

function qs(params: Record<string, string | number>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (String(v) !== '') p.set(k, String(v))
  return p.toString()
}

export function useDues(f: DuesFilters) {
  return useQuery({
    queryKey: ['finance', 'dues', f],
    queryFn: () =>
      apiFetch<Paged<DuesRow>>(
        `/compliance/dues/?${qs({ tab: f.tab, zone: f.zone, capacity: f.capacity, search: f.search, page: f.page })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useDuesSummary() {
  return useQuery({
    queryKey: ['finance', 'dues', 'summary'],
    queryFn: () => apiFetch<DuesSummary>('/compliance/dues/summary/'),
  })
}

export function useInvoices(f: {
  status: string
  kind: string
  search: string
  page: number
  /** Only the invoices of one application (all stages, X2.3). */
  application?: string
  enabled?: boolean
}) {
  return useQuery({
    enabled: f.enabled ?? true,
    queryKey: ['finance', 'invoices', f],
    queryFn: () =>
      apiFetch<Paged<Invoice>>(
        `/finance/invoices/?${qs({
          status: f.status,
          kind: f.kind,
          search: f.search,
          page: f.page,
          application: f.application ?? '',
        })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

/** Every invoice of one application, whatever its stage or status (the payments panel). */
export function useApplicationInvoices(applicationId: string) {
  return useQuery({
    queryKey: ['finance', 'invoices', 'application', applicationId],
    queryFn: () =>
      apiFetch<Paged<Invoice>>(`/finance/invoices/?${qs({ application: applicationId })}`),
  })
}

/** The counter's search by NID: a POST, and a mutation, so the number is in no URL and in no cache
 * key (hard rule 2). Finds the invoices still open. */
export function useInvoiceNidSearch() {
  return useMutation({
    mutationFn: (nid: string) =>
      apiFetch<Invoice[]>('/finance/invoices/search/', {
        method: 'POST',
        body: { nid, status: 'OPEN' },
      }),
  })
}

function refresh(qc: ReturnType<typeof useQueryClient>) {
  void qc.invalidateQueries({ queryKey: ['finance'] })
  void qc.invalidateQueries({ queryKey: ['fitness'] })
  void qc.invalidateQueries({ queryKey: ['fleet', 'profile'] })
  void qc.invalidateQueries({ queryKey: ['citizen'] })
}

/** Development payment (`PAYMENT_MODE=mock`); the server answers 404 when it is off. */
export function useMockPay(portal: 'officer' | 'citizen' = 'officer') {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<Invoice>(
        portal === 'citizen'
          ? `/citizen/invoices/${id}/mock-pay/`
          : `/finance/invoices/${id}/mock-pay/`,
        { method: 'POST' },
      ),
    onSuccess: () => refresh(qc),
  })
}

export function useCancelInvoice() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; reason: string }) =>
      apiFetch<Invoice>(`/finance/invoices/${b.id}/cancel/`, {
        method: 'POST',
        body: { reason: b.reason },
      }),
    onSuccess: () => refresh(qc),
  })
}

export async function invoicePdf(id: string, portal: 'officer' | 'citizen' = 'officer') {
  const link = await apiFetch<{ url: string }>(
    portal === 'citizen' ? `/citizen/invoices/${id}/pdf/` : `/finance/invoices/${id}/pdf/`,
  )
  window.open(link.url, '_blank', 'noopener')
}

export function useCitizenDues() {
  return useQuery({
    queryKey: ['citizen', 'dues'],
    queryFn: () => apiFetch<CitizenDues>('/citizen/dues/'),
  })
}

/** Downloads the Dues list as CSV (audited by the server). */
export async function downloadDuesCsv(f: DuesFilters): Promise<void> {
  const path = `/compliance/dues/?${qs({ tab: f.tab, zone: f.zone, capacity: f.capacity, search: f.search, export: 'csv' })}`
  const token = await getAuthToken()
  const res = await fetch(apiUrl(path), {
    headers: token
      ? { Authorization: `Bearer ${token}`, Accept: 'text/csv' }
      : { Accept: 'text/csv' },
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = 'dues.csv'
  a.click()
  URL.revokeObjectURL(url)
}

export function useWaiveCycle() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; reason: string }) =>
      apiFetch<unknown>(`/compliance/annual-cycles/${b.id}/waive/`, {
        method: 'POST',
        body: { reason: b.reason },
      }),
    onSuccess: () => refresh(qc),
  })
}

export function useMushakRegister(f: MushakFilters) {
  return useQuery({
    queryKey: ['finance', 'mushak', f],
    queryFn: () =>
      apiFetch<Paged<MushakRow>>(
        `/finance/mushak/?${qs({ date_from: f.date_from, date_to: f.date_to, status: f.status, search: f.search, page: f.page })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useVatSummary(f: { date_from: string; date_to: string; group: 'month' | 'fy' }) {
  return useQuery({
    queryKey: ['finance', 'vat-summary', f],
    queryFn: () => apiFetch<VatSummary>(`/finance/vat-summary/?${qs(f)}`),
  })
}

export function useMushakActions() {
  const qc = useQueryClient()
  const done = () => void qc.invalidateQueries({ queryKey: ['finance'] })
  return {
    cancel: useMutation({
      mutationFn: (b: { id: string; reason: string }) =>
        apiFetch<MushakRow>(`/finance/mushak/${b.id}/cancel/`, {
          method: 'POST',
          body: { reason: b.reason },
        }),
      onSuccess: done,
    }),
    regenerate: useMutation({
      mutationFn: (id: string) =>
        apiFetch<MushakRow>(`/finance/mushak/${id}/regenerate/`, { method: 'POST' }),
      onSuccess: done,
    }),
  }
}

export async function mushakPdf(path: string) {
  const link = await apiFetch<{ url: string }>(path)
  window.open(link.url, '_blank', 'noopener')
}

export interface MushakSettings {
  bin: string
  bin_pending: boolean
  supplier_name_bn: string
  supplier_name_en: string
  supplier_address_bn: string
  supplier_address_en: string
}

export function useMushakSettings() {
  return useQuery({
    queryKey: ['finance', 'mushak-settings'],
    queryFn: () => apiFetch<MushakSettings>('/finance/mushak-settings/'),
  })
}

export function useSaveMushakSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: Partial<MushakSettings>) =>
      apiFetch<MushakSettings>('/finance/mushak-settings/', { method: 'PUT', body: b }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['finance'] }),
  })
}

/** Downloads the register (CSV or Excel) with the page's date and status filters. */
export async function downloadMushak(f: MushakFilters, as: 'csv' | 'xlsx'): Promise<void> {
  const path = `/finance/mushak/export/?${qs({ date_from: f.date_from, date_to: f.date_to, status: f.status, search: f.search, as })}`
  const token = await getAuthToken()
  const res = await fetch(apiUrl(path), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = `mushak63_register.${as}`
  a.click()
  URL.revokeObjectURL(url)
}

/** The payees and which of them the signed-in user may record counter and pay-order payments for. */
export function usePayees() {
  return useQuery({
    queryKey: ['finance', 'payees'],
    queryFn: () =>
      apiFetch<{
        payees: Array<{
          code: string
          name_bn: string
          name_en: string
          bin: string
          may_record: boolean
        }>
      }>('/finance/payees/'),
    staleTime: 5 * 60_000,
  })
}
