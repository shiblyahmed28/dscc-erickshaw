import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Appeal, CitizenAppealState, Paged } from '../types'

const ROOT = '/workflow/appeals'

export function useAppeals(status: 'pending' | 'decided', page: number) {
  return useQuery({
    queryKey: ['appeals', 'list', status, page],
    queryFn: () => apiFetch<Paged<Appeal>>(`${ROOT}/?status=${status}&page=${page}`),
    placeholderData: keepPreviousData,
  })
}

export function useAppeal(id: string | undefined) {
  return useQuery({
    queryKey: ['appeals', 'detail', id],
    queryFn: () => apiFetch<Appeal>(`${ROOT}/${id}/`),
    enabled: !!id,
  })
}

export function useDecideAppeal(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { decision: 'UPHELD' | 'OVERTURNED'; note: string }) =>
      apiFetch<Appeal>(`${ROOT}/${id}/decide/`, { method: 'POST', body: b }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['appeals'] }),
  })
}

/** Counter staff file an appeal for the applicant. */
export function useCounterAppeal(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (grounds: string) =>
      apiFetch<Appeal>(`/workflow/applications/${applicationId}/appeal/`, {
        method: 'POST',
        body: { grounds },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['appeals'] })
      await qc.invalidateQueries({ queryKey: ['applications'] })
    },
  })
}

export function useCitizenAppeal(applicationId: string) {
  return useQuery({
    queryKey: ['citizen', 'appeal', applicationId],
    queryFn: () => apiFetch<CitizenAppealState>(`/citizen/applications/${applicationId}/appeal/`),
  })
}

export function useFileCitizenAppeal(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { grounds: string; file_ids: string[] }) =>
      apiFetch<CitizenAppealState>(`/citizen/applications/${applicationId}/appeal/`, {
        method: 'POST',
        body: b,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['citizen'] })
    },
  })
}
