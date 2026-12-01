import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export type CaseStatus = 'FILED' | 'SETTLED' | 'FORWARDED_TO_COURT' | 'WITHDRAWN'

export interface Offence {
  offence_code: string
  title_bn: string
  title_en: string
}

export interface Evidence {
  id: string
  file_id: string
  file_name: string
  sha256: string
  captured_at: string
  captured_by_name: string
}

export interface CaseAction {
  action: 'suspend'
  label_bn: string
  label_en: string
  url: string
  /** the case the suspension is for: the registration's status history links it (X1.3) */
  case_id: string
}

export interface EnforcementCase {
  id: string
  case_no: string
  offence: Offence
  subject_type: 'VEHICLE' | 'DRIVER' | 'OWNER'
  status: CaseStatus
  fine_amount: string
  filed_at: string | null
  resolved_at: string | null
  resolution_note: string
  invoice: { id: string; invoice_no: string; status: string; total: string } | null
  evidence: Evidence[]
  actions: CaseAction[]
  is_closed: boolean
}

export interface CasePage {
  results: EnforcementCase[]
  count: number
}

export type CaseMove = 'settle' | 'forward-to-court' | 'withdraw'

export function useCases() {
  return useQuery({
    queryKey: ['enforcement', 'cases'],
    queryFn: async () => {
      const res = await apiFetch<CasePage | EnforcementCase[]>('/enforcement/cases/')
      return Array.isArray(res) ? { results: res, count: res.length } : res
    },
  })
}

export function useCase(id: string) {
  return useQuery({
    queryKey: ['enforcement', 'case', id],
    queryFn: () => apiFetch<EnforcementCase>(`/enforcement/cases/${id}/`),
    enabled: Boolean(id),
  })
}

export function useCaseActions(id: string) {
  const client = useQueryClient()
  const refresh = () => client.invalidateQueries({ queryKey: ['enforcement'] })
  const move = useMutation({
    mutationFn: ({ action, note }: { action: CaseMove; note: string }) =>
      apiFetch(`/enforcement/cases/${id}/${action}/`, {
        method: 'POST',
        body: { resolution_note: note },
      }),
    onSuccess: refresh,
  })
  const attach = useMutation({
    mutationFn: (fileId: string) =>
      apiFetch(`/enforcement/cases/${id}/attach-evidence/`, {
        method: 'POST',
        body: { file_ids: [fileId] },
      }),
    onSuccess: refresh,
  })
  const suspend = useMutation({
    mutationFn: ({ url, reason, caseId }: { url: string; reason: string; caseId: string }) =>
      // the API gives the full path; the client adds the /api/v1 prefix itself
      apiFetch(url.replace(/^\/api\/v1/, ''), {
        method: 'POST',
        body: { reason, case_id: caseId },
      }),
    onSuccess: refresh,
  })
  return { move, attach, suspend }
}

// ------------------------------------------------------------ offences and fines (X1.3)

export interface OffenceFine {
  id: string
  code: string
  fine_amount: string
  repeat_amount: string
  vat_applicable: boolean
  effective_from: string
  effective_to: string | null
}

export interface OffenceRow {
  id: string
  offence_code: string
  title_bn: string
  title_en: string
  description_bn: string
  description_en: string
  rule_ref: string
  fine_amount: string | null
  repeat_amount: string | null
  current: OffenceFine | null
  upcoming: OffenceFine | null
  is_active: boolean
}

export interface FineChange {
  fine_amount: string
  repeat_amount: string
  vat_applicable: boolean
  effective_from: string
  reason: string
}

export interface NewOffence {
  offence_code: string
  title_bn: string
  title_en: string
  fine_amount: string
  repeat_amount: string
}

export interface FinePlan {
  plan: {
    kind: 'change' | 'edit' | 'delete'
    effective_from: string | null
    effective_to: string | null
    adjusts: {
      id: string
      effective_from: string
      old_effective_to: string | null
      new_effective_to: string | null
    }[]
    deletes: string | null
    back_dated: boolean
    open_deadlines: unknown[]
  }
  version: OffenceFine | null
}

/** Every offence with today's fine (inactive ones too: the administrator's list). */
export function useOffenceAdmin() {
  return useQuery({
    queryKey: ['enforcement', 'offences', 'all'],
    queryFn: () => apiFetch<OffenceRow[]>('/enforcement/offence-types/?all=1'),
  })
}

export function useOffenceActions() {
  const client = useQueryClient()
  const refresh = () => client.invalidateQueries({ queryKey: ['enforcement', 'offences'] })
  const changeFine = (id: string, body: FineChange, dryRun: boolean) =>
    apiFetch<FinePlan>(`/enforcement/offence-types/${id}/change-fine/`, {
      method: 'POST',
      body: { ...body, dry_run: dryRun },
    }).then((r) => {
      if (!dryRun) void refresh()
      return r
    })
  const create = useMutation({
    mutationFn: (body: NewOffence) =>
      apiFetch<OffenceRow>('/enforcement/offence-types/', { method: 'POST', body }),
    onSuccess: refresh,
  })
  const setActive = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      apiFetch<OffenceRow>(`/enforcement/offence-types/${id}/`, {
        method: 'PATCH',
        body: { is_active: active },
      }),
    onSuccess: refresh,
  })
  return { changeFine, create, setActive }
}
