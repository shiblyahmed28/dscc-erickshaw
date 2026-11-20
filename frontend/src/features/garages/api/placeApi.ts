import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { GeoCollection } from '@/shared/map/geo'
import { KIND_PATH, type Place, type PlaceBody, type PlaceKind, type PlaceStatus } from '../types'

const base = (kind: PlaceKind) => `/geo/${KIND_PATH[kind]}/`

export function usePlaces(kind: PlaceKind, status = '') {
  return useQuery({
    queryKey: ['geo', 'places', kind, status],
    queryFn: () => apiFetch<Place[]>(`${base(kind)}${status ? `?status=${status}` : ''}`),
  })
}

export function usePlacesGeoJson(kind: PlaceKind) {
  return useQuery({
    queryKey: ['geo', 'places', kind, 'geojson'],
    queryFn: () => apiFetch<GeoCollection>(`${base(kind)}geojson/`),
  })
}

export function usePlace(kind: PlaceKind, id: string | undefined) {
  const list = usePlaces(kind)
  return { ...list, data: list.data?.find((p) => p.id === id) }
}

export function usePlaceActions(kind: PlaceKind) {
  const qc = useQueryClient()
  const done = { onSuccess: () => qc.invalidateQueries({ queryKey: ['geo', 'places'] }) }
  return {
    create: useMutation({
      mutationFn: (body: PlaceBody) => apiFetch<Place>(base(kind), { method: 'POST', body }),
      ...done,
    }),
    update: useMutation({
      mutationFn: (b: { id: string; body: Partial<PlaceBody> }) =>
        apiFetch<Place>(`${base(kind)}${b.id}/`, { method: 'PATCH', body: b.body }),
      ...done,
    }),
    setStatus: useMutation({
      mutationFn: (b: { id: string; status: PlaceStatus; reason: string }) =>
        apiFetch<Place>(`${base(kind)}${b.id}/status/`, {
          method: 'POST',
          body: { status: b.status, reason: b.reason },
        }),
      ...done,
    }),
  }
}
