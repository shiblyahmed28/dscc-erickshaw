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
    mutationFn: ({ url, reason }: { url: string; reason: string }) =>
      // the API gives the full path; the client adds the /api/v1 prefix itself
      apiFetch(url.replace(/^\/api\/v1/, ''), { method: 'POST', body: { reason } }),
    onSuccess: refresh,
  })
  return { move, attach, suspend }
}
