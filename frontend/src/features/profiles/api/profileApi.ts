import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type {
  CardLink,
  DriverSummary,
  OwnerSummary,
  SearchResults,
  TimelinePage,
  VehicleProfile,
} from '../types'

export function useVehicleProfile(id: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'profile', 'vehicle', id],
    queryFn: () => apiFetch<VehicleProfile>(`/fleet/vehicles/${id}/profile/`),
    enabled: !!id,
  })
}

export function useOwnerSummary(id: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'profile', 'owner', id],
    queryFn: () => apiFetch<OwnerSummary>(`/person/owners/${id}/summary/`),
    enabled: !!id,
  })
}

export function useDriverSummary(id: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'profile', 'driver', id],
    queryFn: () => apiFetch<DriverSummary>(`/person/drivers/${id}/summary/`),
    enabled: !!id,
  })
}

export type TimelineSubject = { kind: 'vehicle' | 'person'; id: string }

const timelinePath = (s: TimelineSubject) =>
  s.kind === 'vehicle' ? `/fleet/vehicles/${s.id}/timeline/` : `/person/persons/${s.id}/timeline/`

/** Newest first; "load more" asks for items older than the last one shown. */
export function useTimeline(subject: TimelineSubject, pageSize = 10) {
  return useInfiniteQuery({
    queryKey: ['fleet', 'profile', 'timeline', subject.kind, subject.id],
    initialPageParam: '',
    queryFn: ({ pageParam }) => {
      const p = new URLSearchParams({ limit: String(pageSize) })
      if (pageParam) p.set('before', pageParam)
      return apiFetch<TimelinePage>(`${timelinePath(subject)}?${p.toString()}`)
    },
    getNextPageParam: (last) => last.next_before ?? undefined,
  })
}

export function useIssueCard(personId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { reason: string; previous_status: 'LOST' | 'REVOKED' }) =>
      apiFetch(`/person/drivers/${personId}/issue-card/`, { method: 'POST', body }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['fleet'] })
    },
  })
}

export function fetchCardLink(personId: string, version?: number): Promise<CardLink> {
  const q = version ? `?version=${version}` : ''
  return apiFetch<CardLink>(`/person/drivers/${personId}/card-pdf/${q}`)
}

const NID_LENGTHS = new Set([10, 13, 17])

/** Digits typed in either script, separators removed. */
export function nidDigits(q: string): string {
  const ascii = q.replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d)))
  return ascii.replace(/[\s-]/g, '')
}

export const looksLikeNid = (q: string) => {
  const d = nidDigits(q)
  return /^\d+$/.test(d) && NID_LENGTHS.has(d.length)
}

export const SEARCH_MIN = 3

/** Text search: `?q=` (a typed NID never goes here, see ``useNidSearch``). */
export function useTextSearch(q: string) {
  const term = q.trim()
  return useQuery({
    queryKey: ['search', term],
    queryFn: () => apiFetch<SearchResults>(`/search/?q=${encodeURIComponent(term)}`),
    enabled: term.length >= SEARCH_MIN && !looksLikeNid(term),
    staleTime: 15_000,
  })
}

/** A full NID is sent in the request body and kept out of every cache key and address. */
export function useNidSearch() {
  return useMutation({
    mutationFn: (nid: string) =>
      apiFetch<SearchResults>('/search/', { method: 'POST', body: { q: nid } }),
  })
}
