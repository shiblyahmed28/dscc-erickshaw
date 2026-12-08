import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** The garage applications the garage inspector may reach (X7.2): the ones waiting for the
 * site visit. The applicant is shown in full (ADR-X01): nothing is masked on a staff screen. */
export interface GarageSiteVisitRow {
  id: string
  application_no: string
  state: string
  /** The open stage's name: the state alone says "awaiting issue" during the visit. */
  stage_bn: string
  stage_en: string
  applicant_name: string
  /** What the application asks for: the garage, the charging point, or both. */
  wants_garage: boolean
  wants_charging: boolean
  /** The checklist kinds the inspector fills (the garage one, the charging one, or both). */
  checklist_kinds: string[]
}

const ROOT = '/garage/site-visit'

export function useGarageSiteVisitList() {
  return useQuery({
    queryKey: ['garage', 'site-visit', 'list'],
    queryFn: () => apiFetch<{ rows: GarageSiteVisitRow[] }>(`${ROOT}/applications/`),
  })
}
