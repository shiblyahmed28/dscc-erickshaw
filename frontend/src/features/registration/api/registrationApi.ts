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

function useInvalidate() {
  const qc = useQueryClient()
  return async () => {
    await qc.invalidateQueries({ queryKey: ['registrations'] })
    await qc.invalidateQueries({ queryKey: ['applications'] })
  }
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

export const registrationFile = (id: string, kind: 'plate' | 'plate-sheet' | 'blue-book') =>
  `${ROOT}/${id}/${kind}-pdf/`
