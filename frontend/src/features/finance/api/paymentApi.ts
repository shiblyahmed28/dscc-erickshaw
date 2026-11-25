import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Paged } from '../types'

/** A channel code (BKASH, EKPAY, JANATA, DHAKA_BANK, BRAC, MTB, COMMUNITY, SHIMANTO, DBBL_NEXUS, COUNTER, PAY_ORDER …). */
export type PayChannel = string

/** One button of the payment page (W3.1): how it is paid is `mode`. */
export interface ChannelButton {
  code: string
  name_bn: string
  name_en: string
  kind: 'WALLET' | 'BANK' | 'CARD' | 'COUNTER' | 'PAY_ORDER'
  logo: string
  mode: 'CHECKOUT' | 'COUNTER' | 'PAY_ORDER'
  sort_order: number
}
export type PaymentStatus =
  'INITIATED' | 'PENDING' | 'SUCCESS' | 'FAILED' | 'CANCELLED' | 'REVERSED'

export interface CitizenPayment {
  payment_no: string
  invoice_no: string
  channel: string
  amount: string
  currency: string
  status: PaymentStatus
  paid_at: string | null
  failure_code: string
  instructions: string
  created_at: string
  receipt_id: string | null
  redirect_url?: string
}

export interface StaffPayment {
  id: string
  payment_no: string
  invoice_id: string
  invoice_no: string
  payer: { bn: string; en: string } | null
  channel: string
  amount: string
  currency: string
  status: PaymentStatus
  gateway_txn_id: string | null
  reference: string
  paid_at: string | null
  failure_code: string
  failure_reason: string
  bank_name: string
  bank_branch: string
  slip_no: string
  slip_date: string | null
  verified_at: string | null
  reversed_at: string | null
  reverse_reason: string
  created_at: string
  receipt: { id: string; receipt_no: string } | null
  raw: { request: unknown; response: unknown } | null
}

export interface BankSlip {
  bank_name: string
  bank_branch: string
  slip_no: string
  slip_date: string
  amount: string
}

export const OPEN_STATES: PaymentStatus[] = ['INITIATED', 'PENDING']

// ------------------------------------------------------------------ citizen

export function usePayChannels() {
  return useQuery({
    queryKey: ['citizen', 'pay', 'channels'],
    queryFn: () =>
      apiFetch<{
        online: PayChannel[]
        channels: ChannelButton[]
        bank_deposit: boolean
        mock: boolean
      }>('/citizen/pay/channels/'),
  })
}

export function useStartPayment(invoiceId: string) {
  return useMutation({
    mutationFn: (channel: PayChannel) =>
      apiFetch<CitizenPayment>(`/citizen/invoices/${invoiceId}/pay/`, {
        method: 'POST',
        body: { channel },
        headers: { 'Idempotency-Key': `${invoiceId}-${channel}-${Date.now()}` },
      }),
  })
}

export function useCitizenBankDeposit(invoiceId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: BankSlip) =>
      apiFetch<CitizenPayment>(`/citizen/invoices/${invoiceId}/bank-deposit/`, {
        method: 'POST',
        body: b,
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['citizen'] }),
  })
}

/** Follows one payment; polls every 3 s while it is still open (the server asks the provider). */
export function usePaymentStatus(paymentNo: string | null) {
  return useQuery({
    queryKey: ['citizen', 'payment', paymentNo],
    queryFn: () => apiFetch<CitizenPayment>(`/citizen/payments/${paymentNo}/`),
    enabled: !!paymentNo,
    refetchInterval: (q) =>
      q.state.data && OPEN_STATES.includes(q.state.data.status) ? 3000 : false,
  })
}

export function useMyPayments() {
  return useQuery({
    queryKey: ['citizen', 'payments'],
    queryFn: () => apiFetch<CitizenPayment[]>('/citizen/payments/'),
  })
}

export async function citizenReceipt(paymentNo: string): Promise<void> {
  const link = await apiFetch<{ url: string }>(`/citizen/payments/${paymentNo}/receipt/`)
  window.open(link.url, '_blank', 'noopener')
}

// ------------------------------------------------------------------ officer

export interface PaymentFilters {
  channel?: string
  status?: string
  search?: string
  awaiting_verification?: boolean
  page?: number
}

export function usePayments(f: PaymentFilters) {
  const p = new URLSearchParams()
  if (f.channel) p.set('channel', f.channel)
  if (f.status) p.set('status', f.status)
  if (f.search?.trim()) p.set('search', f.search.trim())
  if (f.awaiting_verification) p.set('awaiting_verification', '1')
  p.set('page', String(f.page ?? 1))
  return useQuery({
    queryKey: ['finance', 'payments', f],
    queryFn: () => apiFetch<Paged<StaffPayment>>(`/finance/payments/?${p.toString()}`),
    placeholderData: keepPreviousData,
  })
}

function useRefresh() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: ['finance'] })
    void qc.invalidateQueries({ queryKey: ['citizen'] })
  }
}

export function useRequery() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<StaffPayment>(`/finance/payments/${id}/requery/`, { method: 'POST' }),
    onSuccess: done,
  })
}

export function useReverse() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { id: string; reason: string }) =>
      apiFetch<StaffPayment>(`/finance/payments/${b.id}/reverse/`, {
        method: 'POST',
        body: { reason: b.reason },
      }),
    onSuccess: done,
  })
}

export function useVerifyDeposit() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { id: string; approve: boolean; reason?: string }) =>
      apiFetch<StaffPayment>(`/finance/payments/${b.id}/verify/`, {
        method: 'POST',
        body: { approve: b.approve, reason: b.reason ?? '' },
      }),
    onSuccess: done,
  })
}

export function useCounterCash() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { invoice_id: string; amount: string; reference: string }) =>
      apiFetch<StaffPayment>('/finance/payments/counter/', { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useCounterBank() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: BankSlip & { invoice_id: string }) =>
      apiFetch<StaffPayment>('/finance/payments/bank-deposit/', { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export async function staffReceipt(receiptId: string): Promise<void> {
  const link = await apiFetch<{ url: string }>(`/finance/receipts/${receiptId}/pdf/`)
  window.open(link.url, '_blank', 'noopener')
}

/** An operator of the payee records a pay order handed in at the counter (W3.1). */
export interface PayOrderBody {
  invoice_id: string
  order_no: string
  bank_name: string
  bank_branch: string
  order_date: string
  amount: string
  scan_file_id?: string | null
}

export function usePayOrder() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: PayOrderBody) =>
      apiFetch<StaffPayment>('/finance/payments/pay-order/', { method: 'POST', body: b }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['finance'] })
    },
  })
}
