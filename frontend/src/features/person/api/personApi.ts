import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { isApiError } from '@/shared/api/errors'
import type {
  DocumentType,
  DriverRow,
  Paginated,
  PersonBody,
  PersonDetail,
  PersonDocument,
  PersonRow,
  TrainingRecord,
} from '../types'

export const PAGE_SIZE = 25
const ROOT = '/person'

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

export interface PersonFilters {
  q: string
  verify_status: '' | 'UNVERIFIED' | 'MANUAL_VERIFIED' | 'API_VERIFIED' | 'FAILED'
  /** Owners the nightly scan flagged as above the per-NID limit. */
  over_limit?: '' | 'true'
}
export const EMPTY_FILTERS: PersonFilters = { q: '', verify_status: '', over_limit: '' }

/** `owners` and `drivers` are the convenience lists; `persons` is the whole registry. */
export function usePersonList<T extends PersonRow = PersonRow>(
  kind: 'owners' | 'drivers' | 'persons',
  filters: PersonFilters,
  page: number,
) {
  return useQuery({
    queryKey: ['person', 'list', kind, filters, page],
    queryFn: () =>
      apiFetch<Paginated<T>>(`${ROOT}/${kind}/?${qs({ ...filters, page, page_size: PAGE_SIZE })}`),
    placeholderData: keepPreviousData,
  })
}

export type DriverList = Paginated<DriverRow>

export function usePerson(id: string | undefined) {
  return useQuery({
    queryKey: ['person', 'detail', id],
    queryFn: () => apiFetch<PersonDetail>(`${ROOT}/persons/${id}/`),
    enabled: !!id,
  })
}

function useInvalidate() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['person'] })
}

/** POST so the NID never appears in a URL or an access log. Resolves to null when not found. */
export function useLookupNid() {
  return useMutation({
    mutationFn: async (nid: string): Promise<PersonDetail | null> => {
      try {
        return await apiFetch<PersonDetail>(`${ROOT}/persons/lookup/`, {
          method: 'POST',
          body: { nid },
        })
      } catch (e) {
        if (isApiError(e) && e.status === 404) return null
        throw e
      }
    },
  })
}

export interface CreateBody extends PersonBody {
  /** Optional: a person can be added without a NID. */
  nid?: string
  as_owner: boolean
  as_driver: boolean
}

export interface SimilarQuery {
  name_bn: string
  date_of_birth: string | null
  mobile: string
}

/** People who look like the one being added without a NID (same name and birth date, or mobile). */
export function useSimilarPersons(q: SimilarQuery) {
  const ready = (q.name_bn.trim() !== '' && !!q.date_of_birth) || q.mobile.trim().length >= 6
  return useQuery({
    queryKey: ['person', 'similar', q.name_bn.trim(), q.date_of_birth, q.mobile.trim()],
    queryFn: () => apiFetch<PersonRow[]>(`${ROOT}/persons/similar/`, { method: 'POST', body: q }),
    enabled: ready,
    staleTime: 30_000,
  })
}

export function useCreatePerson() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: CreateBody) =>
      apiFetch<PersonDetail>(`${ROOT}/persons/`, { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export interface UpdateBody extends Partial<PersonBody> {
  nid?: string
  reason?: string
}

export function useUpdatePerson(id: string) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: UpdateBody) =>
      apiFetch<PersonDetail>(`${ROOT}/persons/${id}/`, { method: 'PATCH', body }),
    onSuccess: invalidate,
  })
}

/** The full NID, once per call; the caller must forget it after 30 seconds. */
export function useRevealNid(id: string) {
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<{ nid: string; expires_in: number }>(`${ROOT}/persons/${id}/reveal-nid/`, {
        method: 'POST',
        body: { reason },
      }),
  })
}

export function usePersonActions(id: string) {
  const invalidate = useInvalidate()
  const post = <T>(path: string, body?: unknown) =>
    apiFetch<T>(`${ROOT}/persons/${id}/${path}`, { method: 'POST', ...(body ? { body } : {}) })
  const done = { onSuccess: invalidate }
  return {
    verifyNid: useMutation({ mutationFn: () => post<PersonDetail>('verify-nid/'), ...done }),
    profiles: useMutation({
      mutationFn: (b: { owner?: boolean; driver?: boolean }) => post<PersonDetail>('profiles/', b),
      ...done,
    }),
    addDocument: useMutation({
      mutationFn: (b: { doc_type: DocumentType; file_id: string }) =>
        post<PersonDocument>('documents/', b),
      ...done,
    }),
    verifyDocument: useMutation({
      mutationFn: (b: { docId: string; status: 'VERIFIED' | 'REJECTED'; remarks?: string }) =>
        post<PersonDocument>(`documents/${b.docId}/verify/`, {
          status: b.status,
          remarks: b.remarks ?? '',
        }),
      ...done,
    }),
    addTraining: useMutation({
      mutationFn: (b: {
        provider: string
        course: string
        completed_on: string
        certificate_no?: string
        file_id?: string
      }) => post<TrainingRecord>('training/', b),
      ...done,
    }),
    updateDriver: useMutation({
      mutationFn: (b: {
        blood_group?: string
        brta_licence_no?: string
        brta_licence_expiry?: string | null
        training_status?: string
      }) => apiFetch<DriverRow>(`${ROOT}/drivers/${id}/`, { method: 'PATCH', body: b }),
      ...done,
    }),
  }
}

export function useDocuments(id: string) {
  return useQuery({
    queryKey: ['person', 'documents', id],
    queryFn: () => apiFetch<PersonDocument[]>(`${ROOT}/persons/${id}/documents/`),
  })
}

export function useTraining(id: string) {
  return useQuery({
    queryKey: ['person', 'training', id],
    queryFn: () => apiFetch<TrainingRecord[]>(`${ROOT}/persons/${id}/training/`),
  })
}
