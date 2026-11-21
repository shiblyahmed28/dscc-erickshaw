import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { GeoCollection } from '@/shared/map/geo'
import type { GarageVehicles, HeatWindow, Located, MapSummary, ScanPoint, Viewport } from '../types'

export type GeoLayerKind =
  | 'routes'
  | 'restricted-roads'
  | 'slow-areas'
  | 'charging-points'
  | 'parking-areas'
  | 'garages'
  | 'wards'

const view = (v: Viewport | null) => (v ? `bbox=${v.bbox}&zoom=${v.zoom}` : '')

/** Layer GeoJSON limited to the visible area and simplified by zoom (the server caches it). */
export function useGeoLayer(kind: GeoLayerKind, v: Viewport | null, enabled: boolean) {
  return useQuery({
    queryKey: ['map', 'layer', kind, v?.bbox, v?.zoom],
    queryFn: () => apiFetch<GeoCollection>(`/geo/${kind}/geojson/?${view(v)}`),
    enabled: enabled && v !== null,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  })
}

export function useMapSummary(enabled = true) {
  return useQuery({
    queryKey: ['map', 'summary'],
    queryFn: () => apiFetch<MapSummary>('/reports/map-summary/?period=today'),
    enabled,
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  })
}

export function useHeat(window: HeatWindow, v: Viewport | null, enabled: boolean) {
  return useQuery({
    queryKey: ['map', 'heat', window, v?.bbox, v?.zoom],
    queryFn: () =>
      apiFetch<{ cells: number[][] }>(`/reports/map/heat/?window=${window}&${view(v)}`),
    enabled: enabled && v !== null,
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  })
}

export function useScanPoints(window: HeatWindow, v: Viewport | null, enabled: boolean) {
  return useQuery({
    queryKey: ['map', 'scans', window, v?.bbox],
    queryFn: () =>
      apiFetch<{ results: ScanPoint[] }>(
        `/reports/map/scans/?window=${window}${v ? `&bbox=${v.bbox}` : ''}`,
      ),
    enabled: enabled && v !== null,
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  })
}

export function useLocate() {
  return useMutation({
    mutationFn: (plate: string) =>
      apiFetch<Located>(`/reports/map/locate/?plate=${encodeURIComponent(plate)}`),
  })
}

export function useGarageVehicles(id: string | null) {
  return useQuery({
    queryKey: ['map', 'garage', id],
    queryFn: () => apiFetch<GarageVehicles>(`/geo/garages/${id}/vehicles/`),
    enabled: id !== null,
  })
}
