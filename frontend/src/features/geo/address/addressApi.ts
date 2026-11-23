import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** One row of the address lookups (any signed-in user may read them; docs/API.md `geo/lookup`). */
export interface AreaOption {
  id: string
  name_bn: string
  name_en: string
  ward: string
  ward_number: number
  op_zone: string
  op_zone_code: string
  colour_hex: string
}

export interface WardOption {
  id: string
  number: number
  name_bn: string
  name_en: string
  op_zone: string
  op_zone_code: string
  colour_hex: string
}

export function useAreaSearch(q: string, enabled = true) {
  return useQuery({
    queryKey: ['geo', 'lookup', 'areas', q],
    queryFn: () => apiFetch<AreaOption[]>(`/geo/lookup/areas/?q=${encodeURIComponent(q)}`),
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  })
}

export function useAreaById(id: string | null) {
  return useQuery({
    queryKey: ['geo', 'lookup', 'area', id],
    queryFn: async () => (await apiFetch<AreaOption[]>(`/geo/lookup/areas/?id=${id}`))[0] ?? null,
    enabled: id !== null,
    staleTime: 5 * 60_000,
  })
}

export function useWardOptions() {
  return useQuery({
    queryKey: ['geo', 'lookup', 'wards'],
    queryFn: () => apiFetch<WardOption[]>('/geo/lookup/wards/'),
    staleTime: 10 * 60_000,
  })
}
