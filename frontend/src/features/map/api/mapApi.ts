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
  | 'admin-zones'
  | 'areas'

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

export interface Found {
  kind: 'area' | 'ward'
  name: string
  ward: number
  lat: number | null
  lon: number | null
}

const asciiDigits = (v: string) => v.replace(/[০-৯]/g, (d) => String('০১২৩৪৫৬৭৮৯'.indexOf(d)))

/** Area or ward by name or number (R1.3). Returns ``null`` when nothing matches in the scope. */
export function useFindPlace() {
  return useMutation({
    mutationFn: async (term: string): Promise<Found | null> => {
      const t = asciiDigits(term.trim())
      if (/^\d{1,2}$/.test(t)) {
        const wards = await apiFetch<GeoCollection>('/geo/wards/geojson/')
        const f = wards.features.find((x) => Number(x.properties?.number) === Number(t))
        if (f) {
          const p = f.properties as Record<string, unknown>
          return {
            kind: 'ward',
            name: String(p.name_en || p.name_bn || ''),
            ward: Number(p.number),
            lat: typeof p.lat === 'number' ? p.lat : null,
            lon: typeof p.lon === 'number' ? p.lon : null,
          }
        }
      }
      const rows = await apiFetch<
        {
          name_en: string
          name_bn: string
          ward_number: number
          lat: number | null
          lon: number | null
        }[]
      >(`/geo/areas/?q=${encodeURIComponent(term.trim())}&limit=5`)
      const a = rows.find((r) => r.lat !== null) ?? rows[0]
      return a
        ? {
            kind: 'area',
            name: a.name_bn || a.name_en,
            ward: a.ward_number,
            lat: a.lat,
            lon: a.lon,
          }
        : null
    },
  })
}
