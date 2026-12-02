import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type LicenceRow = S['LicenceList']
export type LicenceDetail = S['LicenceDetail']
export type CitizenLicence = S['CitizenLicence']
export type LicenceKind = S['LicenceKindEnum']
export type LicenceStatus = S['LicenceStatusEnum']
export type LicenceAction = 'suspend' | 'reinstate' | 'cancel'

export const LICENCE_KINDS: LicenceKind[] = [
  'MANUFACTURER',
  'MODEL',
  'LEARNER',
  'DRIVING',
  'GARAGE',
  'CHARGING',
]
export const LICENCE_STATUSES: LicenceStatus[] = [
  'ACTIVE',
  'EXPIRED',
  'SUSPENDED',
  'CANCELLED',
  'CLOSED',
]

export interface LicenceFilters {
  kind: string
  status: string
  ward: string
  expiring: string
  q: string
  page: number
}

interface LicencePage {
  results: LicenceRow[]
  count: number
}

interface FileLink {
  url: string
  expires_at: string
}

function query(filters: LicenceFilters): string {
  const p = new URLSearchParams()
  for (const key of ['kind', 'status', 'ward', 'expiring', 'q'] as const) {
    if (filters[key]) p.set(key, filters[key])
  }
  p.set('page', String(filters.page))
  return p.toString()
}

/** Officer licence list (X3.1): scoped by the server; filters kind, status, ward, expiring. */
export function useLicences(filters: LicenceFilters) {
  return useQuery({
    queryKey: ['licences', 'list', filters],
    queryFn: () => apiFetch<LicencePage>(`/licensing/licences/?${query(filters)}`),
  })
}

export function useLicence(id: string) {
  return useQuery({
    queryKey: ['licences', 'detail', id],
    queryFn: () => apiFetch<LicenceDetail>(`/licensing/licences/${id}/`),
    enabled: Boolean(id),
  })
}

export function useLicenceAction(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ action, reason }: { action: LicenceAction; reason: string }) =>
      apiFetch<LicenceDetail>(`/licensing/licences/${id}/${action}/`, {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['licences'] }),
  })
}

/** Opens the licence PDF (a 5-minute link) in a new tab. */
export function openLicencePdf(path: string): Promise<void> {
  return apiFetch<FileLink>(path).then(({ url }) => {
    window.open(url, '_blank', 'noopener')
  })
}

/** The citizen's own licences ("আমার লাইসেন্স"). */
export function useMyLicences() {
  return useQuery({
    queryKey: ['citizen', 'licences'],
    queryFn: () => apiFetch<CitizenLicence[]>('/citizen/licences/'),
  })
}
