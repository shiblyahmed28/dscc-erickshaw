import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type {
  Activity,
  DrilldownKpi,
  DrillRow,
  Kpis,
  MapSummary,
  Paged,
  Pipeline,
  Trend,
  ZonePage,
} from '../types'

const ROOT = '/reports'
/** Auto-refresh every 60 s; TanStack pauses it while the tab is hidden. */
export const REFRESH_MS = 60_000
const live = { refetchInterval: REFRESH_MS, refetchIntervalInBackground: false } as const

export function useKpis(query: string) {
  return useQuery({
    queryKey: ['dashboard', 'kpis', query],
    queryFn: () => apiFetch<Kpis>(`${ROOT}/kpis/?${query}`),
    placeholderData: keepPreviousData,
    ...live,
  })
}

export function useMapSummary(query: string) {
  return useQuery({
    queryKey: ['dashboard', 'map', query],
    queryFn: () => apiFetch<MapSummary>(`${ROOT}/map-summary/?${query}`),
    placeholderData: keepPreviousData,
    ...live,
  })
}

export function useTrend(
  metric: 'revenue' | 'registrations' | 'applications' | 'scans',
  query: string,
  enabled = true,
) {
  return useQuery({
    queryKey: ['dashboard', 'trend', metric, query],
    queryFn: () => apiFetch<Trend>(`${ROOT}/trends/?metric=${metric}&group=day&${query}`),
    placeholderData: keepPreviousData,
    enabled,
    ...live,
  })
}

export function usePipeline(query: string, service = '') {
  return useQuery({
    queryKey: ['dashboard', 'pipeline', query, service],
    queryFn: () =>
      apiFetch<Pipeline>(
        `${ROOT}/pipeline/?${query}${service ? `${query ? '&' : ''}service=${encodeURIComponent(service)}` : ''}`,
      ),
    placeholderData: keepPreviousData,
    ...live,
  })
}

export function useActivity(query: string) {
  return useQuery({
    queryKey: ['dashboard', 'activity', query],
    queryFn: () => apiFetch<Activity>(`${ROOT}/activity/?limit=12&${query}`),
    ...live,
  })
}

export function useDrilldown(
  kpi: DrilldownKpi | null,
  query: string,
  page = 1,
  pageSize = 10,
  extra = '',
) {
  return useQuery({
    queryKey: ['dashboard', 'drill', kpi, query, page, pageSize, extra],
    queryFn: () =>
      apiFetch<Paged<DrillRow>>(
        `${ROOT}/drilldown/${kpi}/?${query}&page=${page}&page_size=${pageSize}${extra}`,
      ),
    enabled: kpi !== null,
    placeholderData: keepPreviousData,
  })
}

export function useZonePage(code: string | undefined, query: string) {
  return useQuery({
    queryKey: ['dashboard', 'zone', code, query],
    queryFn: () => apiFetch<ZonePage>(`${ROOT}/zone/${code}/?${query}`),
    enabled: !!code,
    placeholderData: keepPreviousData,
    ...live,
  })
}
