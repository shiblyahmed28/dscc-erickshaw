import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Paged, Registration } from '../types'

const ROOT = '/fleet/registrations'

export interface RegistrationFilters {
  search?: string
  status?: string
  eligible?: '' | 'true' | 'false'
  zone?: string
  vehicle?: string
  application?: string
}

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

export function useRegistrations(filters: RegistrationFilters, page = 1, enabled = true) {
  return useQuery({
    queryKey: ['registrations', filters, page],
    queryFn: () => apiFetch<Paged<Registration>>(`${ROOT}/?${qs({ ...filters, page })}`),
    enabled,
    placeholderData: keepPreviousData,
  })
}

/** One registration by id. */
export function useRegistrationById(id: string | null | undefined, enabled = true) {
  return useQuery({
    queryKey: ['registrations', 'one', id],
    queryFn: () => apiFetch<Registration>(`${ROOT}/${id}/`),
    enabled: enabled && Boolean(id),
    retry: false,
  })
}

function useInvalidate() {
  const qc = useQueryClient()
  return async () => {
    await qc.invalidateQueries({ queryKey: ['registrations'] })
    await qc.invalidateQueries({ queryKey: ['applications'] })
  }
}

export interface RegistrationHistoryRow {
  from_status: string
  to_status: string
  reason: string
  at: string
  actor_name: string
  actor_name_bn?: string
}

export function useRegistrationHistory(id: string) {
  return useQuery({
    queryKey: ['registrations', id, 'history'],
    queryFn: () => apiFetch<RegistrationHistoryRow[]>(`${ROOT}/${id}/history/`),
  })
}

/** Suspend an active registration, or reinstate a suspended one; both need a reason. */
export function useStanding(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: ({ action, reason }: { action: 'suspend' | 'reinstate'; reason: string }) =>
      apiFetch<Registration>(`${ROOT}/${id}/${action}/`, { method: 'POST', body: { reason } }),
    onSuccess: done,
  })
}

export function useRegenerate(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: () => apiFetch<Registration>(`${ROOT}/${id}/regenerate/`, { method: 'POST' }),
    onSuccess: done,
  })
}

export function useReissueQr(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<Registration>(`${ROOT}/${id}/reissue-qr/`, { method: 'POST', body: { reason } }),
    onSuccess: done,
  })
}

export function useRetryIssuance(applicationId: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: () =>
      apiFetch(`/workflow/applications/${applicationId}/retry-issuance/`, { method: 'POST' }),
    onSuccess: done,
  })
}

export const registrationFile = (id: string, kind: 'plate' | 'card' | 'blue-book') =>
  `${ROOT}/${id}/${kind}-pdf/`

export interface PlatePrintStatus {
  can_print: boolean
  reasons: string[]
  cycle_no: number
  unpaid_invoices: string[]
  fee_required: boolean
  fee_paid: boolean
  open_fee_invoice: { id: string; invoice_no: string } | null
  can_create_fee_invoice: boolean
  /** Card only (X17): False when the owner has no photo, so the officer may upload one. */
  has_photo?: boolean
  last_print: { id: string; cycle_no: number; printed_at: string; invoice_no: string } | null
}

export type PrintKind = 'plate' | 'card'
const PATHS = {
  plate: { status: 'print-status', invoice: 'print-fee-invoice', print: 'print-plate' },
  card: { status: 'card-status', invoice: 'card-fee-invoice', print: 'print-card' },
} as const

export function usePrintStatus(id: string, kind: PrintKind) {
  return useQuery({
    queryKey: ['registrations', id, kind, 'print-status'],
    queryFn: () => apiFetch<PlatePrintStatus>(`${ROOT}/${id}/${PATHS[kind].status}/`),
  })
}

export function usePrintActions(id: string, kind: PrintKind) {
  const qc = useQueryClient()
  const done = async () => {
    await qc.invalidateQueries({ queryKey: ['registrations'] })
    // a printed plate or card can be handed over from now on
    await qc.invalidateQueries({ queryKey: ['approvals', 'handover', id] })
  }
  const invoice = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; invoice_no: string }>(`${ROOT}/${id}/${PATHS[kind].invoice}/`, {
        method: 'POST',
      }),
    onSuccess: done,
  })
  const print = useMutation({
    mutationFn: () =>
      apiFetch<{ url: string }>(`${ROOT}/${id}/${PATHS[kind].print}/`, { method: 'POST' }),
    onSuccess: done,
  })
  return { invoice, print }
}

/** X17: the officer's "Upload owner photo" (a PERSON_DOC file, then this call) for the card. */
export function useCardOwnerPhoto(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (fileId: string) =>
      apiFetch<{ id: string }>(`${ROOT}/${id}/card-owner-photo/`, {
        method: 'POST',
        body: { file_id: fileId },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['registrations'] }),
  })
}

/** X17: a super admin re-prints a defective card of the current cycle (reason required). */
export function useCardReprintDefect(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<{ url: string }>(`${ROOT}/${id}/card-reprint-defect/`, {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['registrations'] }),
  })
}
