import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export type RefundStatus = 'REQUESTED' | 'APPROVED' | 'DENIED' | 'PAID_OUT'
export type RefundMethod = 'SAME_CHANNEL' | 'BANK_TRANSFER' | 'CASH'

export interface Refund {
  id: string
  refund_no: string
  status: RefundStatus
  payment_no: string
  invoice_no: string
  payee: string
  channel: string
  amount: string
  base_amount: string
  vat_amount: string
  tax_amount: string
  reason: string
  decision_note: string
  payout_method: string
  payout_ref: string
  requested_at: string
}

export type LineStatus =
  | 'MATCHED'
  | 'MISSING_IN_SYSTEM'
  | 'MISSING_IN_STATEMENT'
  | 'AMOUNT_MISMATCH'
  | 'DUPLICATE_IN_STATEMENT'
  | 'OTHER_PAYEE'

export interface ReconBatch {
  id: string
  channel: string
  statement_date: string
  status: 'OPEN' | 'RECONCILED'
  line_count: number
  counts: Partial<Record<LineStatus, number>>
  unresolved: number
}

export interface ReconLine {
  id: string
  row_no: number
  txn_id: string
  amount: string
  reference: string
  status: LineStatus
  payment_no: string | null
  payment_id: string | null
  payment_amount: string | null
  resolution: 'NONE' | 'LINKED' | 'EXPLAINED'
  note: string
}

export interface CounterDay {
  id: string
  operator: { id: string; name: string }
  day: string
  status: 'OPEN' | 'CLOSED' | 'VERIFIED'
  cash_system: string
  cash_counted: string | null
  difference: string
  totals: Record<string, Record<string, string>>
  note: string
}

export function useRefunds(status = '', page = 1) {
  return useQuery({
    queryKey: ['finance', 'refunds', status, page],
    queryFn: () =>
      apiFetch<{ count: number; results: Refund[] }>(
        `/finance/refunds/?page=${page}${status ? `&status=${status}` : ''}`,
      ),
    placeholderData: keepPreviousData,
  })
}

function useRefresh() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: ['finance'] })
  }
}

export function useRequestRefund() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { payment_id: string; reason: string; amount?: string }) =>
      apiFetch<Refund>('/finance/refunds/request/', { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useDecideRefund() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { id: string; approve: boolean; note: string }) =>
      apiFetch<Refund>(`/finance/refunds/${b.id}/decide/`, {
        method: 'POST',
        body: { approve: b.approve, note: b.note },
      }),
    onSuccess: done,
  })
}

export function usePayoutRefund() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { id: string; method: RefundMethod; reference: string }) =>
      apiFetch<Refund>(`/finance/refunds/${b.id}/payout/`, {
        method: 'POST',
        body: { method: b.method, reference: b.reference },
      }),
    onSuccess: done,
  })
}

export function useBatches(page = 1) {
  return useQuery({
    queryKey: ['finance', 'recon', 'list', page],
    queryFn: () =>
      apiFetch<{ count: number; results: ReconBatch[] }>(`/finance/reconciliations/?page=${page}`),
    placeholderData: keepPreviousData,
  })
}

export function useBatch(id: string | null) {
  return useQuery({
    queryKey: ['finance', 'recon', id],
    queryFn: () => apiFetch<ReconBatch & { lines: ReconLine[] }>(`/finance/reconciliations/${id}/`),
    enabled: !!id,
  })
}

export function useImportStatement() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { channel: string; statement_date: string; csv: string }) =>
      apiFetch<ReconBatch>('/finance/reconciliations/', { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useResolveLine() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: {
      id: string
      action: 'link' | 'explain'
      payment_no?: string
      note: string
    }) =>
      apiFetch<{ line: ReconLine; batch: ReconBatch }>(
        `/finance/reconciliations/lines/${b.id}/resolve/`,
        { method: 'POST', body: { action: b.action, payment_no: b.payment_no, note: b.note } },
      ),
    onSuccess: done,
  })
}

export function useMyDay() {
  return useQuery({
    queryKey: ['finance', 'day', 'mine'],
    queryFn: () => apiFetch<CounterDay>('/finance/counter-days/?scope=mine'),
  })
}

export function useDays(status = 'CLOSED', enabled = true) {
  return useQuery({
    queryKey: ['finance', 'day', 'list', status],
    queryFn: () =>
      apiFetch<{ results: CounterDay[] }>(`/finance/counter-days/?status=${status}&page_size=100`),
    retry: false,
    enabled,
  })
}

export function useCloseDay() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { cash_counted: string; note: string }) =>
      apiFetch<CounterDay>('/finance/counter-days/close/', { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useVerifyDay() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<CounterDay>(`/finance/counter-days/${id}/verify/`, { method: 'POST' }),
    onSuccess: done,
  })
}
