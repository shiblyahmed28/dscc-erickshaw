import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { GeoCollection } from '@/shared/map/geo'
import type { AdminZone, LayerKind, LayerRow, OpZone, Ward } from '../types'

const stale = 60_000

export function useZones(enabled = true) {
  return useQuery({
    queryKey: ['geo', 'op-zones'],
    queryFn: () => apiFetch<OpZone[]>('/geo/op-zones/'),
    enabled,
    staleTime: stale,
  })
}

export function useZonesGeoJson() {
  return useQuery({
    queryKey: ['geo', 'op-zones', 'geojson'],
    queryFn: () => apiFetch<GeoCollection>('/geo/op-zones/geojson/'),
    staleTime: stale,
  })
}

export function useAdminZones(enabled = true) {
  return useQuery({
    queryKey: ['geo', 'admin-zones'],
    queryFn: () => apiFetch<AdminZone[]>('/geo/admin-zones/'),
    enabled,
    staleTime: stale,
  })
}

export function useWards(enabled = true) {
  return useQuery({
    queryKey: ['geo', 'wards'],
    queryFn: () => apiFetch<Ward[]>('/geo/wards/'),
    enabled,
    staleTime: stale,
  })
}

export function useWardsGeoJson(enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['geo', 'wards', 'geojson'],
    queryFn: () => apiFetch<GeoCollection>('/geo/wards/geojson/'),
    staleTime: stale,
  })
}

function useInvalidateGeo() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['geo'] })
}

export interface ZoneBody {
  zone_number?: number | null
  area_code_bn?: string
  area_code_en?: string
  name_bn?: string
  name_en?: string
  colour_hex?: string
  quota?: number | null
  quota_approval_ref?: string
}

export function useUpdateZone(id: string) {
  const invalidate = useInvalidateGeo()
  return useMutation({
    mutationFn: (body: ZoneBody) =>
      apiFetch<OpZone>(`/geo/op-zones/${id}/`, { method: 'PATCH', body }),
    onSuccess: invalidate,
  })
}

export function useAssignWards() {
  const invalidate = useInvalidateGeo()
  return useMutation({
    mutationFn: (body: { zone: string; wards: string[] }) =>
      apiFetch<{ moved: number[] }>('/geo/wards/assign/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useLayerRows(kind: LayerKind) {
  return useQuery({
    queryKey: ['geo', kind],
    queryFn: () => apiFetch<LayerRow[]>(`/geo/${kind}/`),
    staleTime: stale,
  })
}

export function useLayerGeoJson(kind: LayerKind) {
  return useQuery({
    queryKey: ['geo', kind, 'geojson'],
    queryFn: () => apiFetch<GeoCollection>(`/geo/${kind}/geojson/`),
    staleTime: stale,
  })
}

export function useSaveLayer(kind: LayerKind, id: string | null) {
  const invalidate = useInvalidateGeo()
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      id
        ? apiFetch<LayerRow>(`/geo/${kind}/${id}/`, { method: 'PATCH', body })
        : apiFetch<LayerRow>(`/geo/${kind}/`, { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export interface AdminZoneBody {
  number?: number
  name_bn?: string
  name_en?: string
  is_active?: boolean
}

export function useSaveAdminZone(id: string | null) {
  const invalidate = useInvalidateGeo()
  return useMutation({
    mutationFn: (body: AdminZoneBody) =>
      id
        ? apiFetch<AdminZone>(`/geo/admin-zones/${id}/`, { method: 'PATCH', body })
        : apiFetch<AdminZone>('/geo/admin-zones/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}
