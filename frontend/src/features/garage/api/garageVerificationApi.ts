import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** What the licence verification officer reads of a garage and charging point licence
 * application (X7.1): the applicant in full (no masking), the ticks, the form, the documents
 * and the mock NID check. */
export interface GarageVerification {
  applicant: {
    name_bn: string
    name_en: string
    mobile: string
    email: string
    nid: string
    date_of_birth: string
  }
  wants: { garage: boolean; charging: boolean }
  form: Record<string, Record<string, unknown>>
  documents: {
    id: string
    doc_type: string
    subtype: string
    status: string
    name: string
  }[]
  nid_check: {
    result: string
    matched: string[]
    mismatched: string[]
    checked_at: string
  }
  missing_documents: string[]
  flags: string[]
}

const ROOT = '/garage/verification/'

/** The verification screen of one application. */
export function useGarageVerification(applicationId: string, enabled = true) {
  return useQuery({
    queryKey: ['garage', 'verification', applicationId],
    queryFn: () => apiFetch<GarageVerification>(`${ROOT}${applicationId}/`),
    enabled: enabled && Boolean(applicationId),
  })
}
