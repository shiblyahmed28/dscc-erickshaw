import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type { CitizenDues, DuesFilters, DuesRow, DuesSummary, Invoice, Paged } from '../types'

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

export function useInvoices(f: { status: string; kind: string; search: string; page: number }) {
  return useQuery({
    queryKey: ['finance', 'invoices', f],
    queryFn: () =>
      apiFetch<Paged<Invoice>>(
        `/finance/invoices/?${qs({ status: f.status, kind: f.kind, search: f.search, page: f.page })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

function refresh(qc: ReturnType<typeof useQueryClient>) {
  void qc.invalidateQueries({ queryKey: ['finance'] })
  void qc.invalidateQueries({ queryKey: ['fitness'] })
  void qc.invalidateQueries({ queryKey: ['profiles'] })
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
