import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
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

export type SubjectType = 'VEHICLE' | 'DRIVER' | 'OWNER' | 'DRIVING_LICENCE'

export interface BiLabel {
  bn: string
  en: string
}

/** Staff see the person in full (no masking). */
export interface CasePerson {
  id: string
  name_bn: string
  name_en: string
  nid: string
  mobile: string
}

export interface EnforcementCase {
  id: string
  case_no: string
  offence: Offence
  subject_type: SubjectType
  subject_label: BiLabel
  payer: CasePerson | null
  payer_role: 'OWNER' | 'DRIVER' | ''
  informed_owner: CasePerson | null
  identified_driver: CasePerson | null
  occurred_at: string | null
  place: string
  ward_number: number | null
  notes: string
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

export function useCases(page = 1) {
  return useQuery({
    queryKey: ['enforcement', 'cases', page],
    queryFn: async () => {
      const res = await apiFetch<CasePage | EnforcementCase[]>(`/enforcement/cases/?page=${page}`)
      return Array.isArray(res) ? { results: res, count: res.length } : res
    },
    placeholderData: keepPreviousData,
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

// ------------------------------------------------------------ filing a case (X4.1)

export interface CaseOptions {
  offences: {
    offence_code: string
    title_bn: string
    title_en: string
    fine_amount: string
    repeat_amount: string
  }[]
  divisions: { id: string; name_bn: string; name_en: string }[]
  wards: {
    id: string
    number: number
    name_bn: string
    name_en: string
    division_id: string | null
  }[]
}

export interface SubjectHit {
  subject_type: SubjectType
  subject_id: string
  label: BiLabel
  detail: string
}

export interface CaseDriver {
  driver_profile_id: string
  name_bn: string
  name_en: string
  driver_no: string
}

export interface CasePreview {
  subject: { subject_type: SubjectType; subject_id: string; label: BiLabel }
  payer: CasePerson | null
  payer_role: 'OWNER' | 'DRIVER'
  informed_owner: CasePerson | null
  identified_driver: CaseDriver | null
  drivers: CaseDriver[]
  driver_pays_when_identified: boolean
  fines: {
    offence_code: string
    title_bn: string
    title_en: string
    amount: string
    payable: string
    is_repeat: boolean
  }[]
  total: string
}

export interface FilingBody {
  subject_type: SubjectType
  subject_id: string
  driver_profile_id: string | null
  offence_codes: string[]
  police_division_id: string
  occurred_at: string | null
  place: string
  ward_id: string | null
  notes: string
  evidence_file_ids: string[]
  /** Set once the officer saw the earlier case of the same incident (409) and files anyway. */
  confirm_duplicate?: boolean
}

export function useCaseOptions() {
  return useQuery({
    queryKey: ['enforcement', 'options'],
    queryFn: () => apiFetch<CaseOptions>('/enforcement/cases/options/'),
  })
}

/** The search is a POST and its term stays out of the cache key: it may be a NID. */
export function useSubjectSearch() {
  return useMutation({
    mutationFn: ({ q, byNid }: { q: string; byNid: boolean }) =>
      apiFetch<{ results: SubjectHit[] }>('/enforcement/cases/search/', {
        method: 'POST',
        body: { q, by_nid: byNid },
      }),
  })
}

export function useCasePreview(body: {
  subject_type: SubjectType
  subject_id: string
  driver_profile_id: string | null
  offence_codes: string[]
}) {
  return useQuery({
    queryKey: ['enforcement', 'preview', body],
    queryFn: () => apiFetch<CasePreview>('/enforcement/cases/preview/', { method: 'POST', body }),
    enabled: Boolean(body.subject_id),
    placeholderData: (previous) => previous,
    retry: false,
  })
}

/** One case per offence; the key makes a repeated tap file nothing twice. */
export function useFileCases() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ body, key }: { body: FilingBody; key: string }) =>
      apiFetch<{ cases: EnforcementCase[] }>('/enforcement/cases/file/', {
        method: 'POST',
        body,
        headers: { 'Idempotency-Key': key },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['enforcement'] }),
  })
}
