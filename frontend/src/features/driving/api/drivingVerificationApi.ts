import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** What the licence verification officer reads about the NID check (X6.1): the result of the mock
 * portal check, what matched and what did not, and the papers still missing. */
export interface DrivingVerification {
  applicant: Record<string, unknown> | null
  form: Record<string, Record<string, unknown>>
  documents: { id: string; doc_type: string; subtype: string; status: string; name: string }[]
  nid_check: { result: string; matched: string[]; mismatched: string[]; checked_at: string }
  missing_documents: string[]
  flags: string[]
}

/** The learner permit of an issued application: its number, its validity and the PDF. */
export interface LearnerPermit {
  id: string
  kind: string
  status: string
  licence_no: string
  valid_until: string
  pdf_url: string
  expires_at: string
}

export function useDrivingVerification(applicationId: string) {
  return useQuery({
    queryKey: ['driving', 'verification', applicationId],
    queryFn: () => apiFetch<DrivingVerification>(`/driving/verification/${applicationId}/`),
    enabled: Boolean(applicationId),
  })
}

export function useLearnerPermit(applicationId: string) {
  return useQuery({
    queryKey: ['driving', 'permit', applicationId],
    queryFn: () => apiFetch<LearnerPermit>(`/driving/applications/${applicationId}/permit/`),
    enabled: Boolean(applicationId),
    retry: false,
  })
}
