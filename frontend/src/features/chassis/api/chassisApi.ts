import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type { RowProblems } from '@/shared/i18n/rowProblems'
import type { Chassis, ChassisBatch, ChassisPhotoView, VehicleBattery } from '../types'

const ROOT = '/fleet/chassis'
export const CHASSIS_PAGE_SIZE = 25

export interface Paged<T> {
  count: number
  results: T[]
}

export interface ChassisFilters {
  q: string
  manufacturer: string
  status: string
}
export const EMPTY_CHASSIS_FILTERS: ChassisFilters = { q: '', manufacturer: '', status: '' }

export interface ImportReport {
  rows: number
  create: number
  errors: RowProblems[]
  new_manufacturers: string[]
  batch_id: string | null
}

function useInvalidate() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['fleet', 'chassis'] })
}

export function useChassisList(f: ChassisFilters, page: number) {
  const p = new URLSearchParams({ page: String(page), page_size: String(CHASSIS_PAGE_SIZE) })
  for (const [k, v] of Object.entries(f)) if (v.trim()) p.set(k, v.trim())
  return useQuery({
    queryKey: ['fleet', 'chassis', 'list', f, page],
    queryFn: () => apiFetch<Paged<Chassis>>(`${ROOT}/?${p.toString()}`),
    placeholderData: keepPreviousData,
  })
}

export function useChassis(id: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'chassis', 'one', id],
    queryFn: () => apiFetch<Chassis>(`${ROOT}/${id}/`),
    enabled: !!id,
  })
}

export function useSaveChassis(id?: string) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      id
        ? apiFetch<Chassis>(`${ROOT}/${id}/`, { method: 'PATCH', body })
        : apiFetch<Chassis>(`${ROOT}/`, { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useChassisActions(id: string) {
  const invalidate = useInvalidate()
  const done = { onSuccess: invalidate }
  return {
    block: useMutation({
      mutationFn: (reason: string) =>
        apiFetch<Chassis>(`${ROOT}/${id}/block/`, { method: 'POST', body: { reason } }),
      ...done,
    }),
    unblock: useMutation({
      mutationFn: () => apiFetch<Chassis>(`${ROOT}/${id}/unblock/`, { method: 'POST' }),
      ...done,
    }),
    unfreeze: useMutation({
      mutationFn: (reason: string) =>
        apiFetch<Chassis>(`${ROOT}/${id}/unfreeze/`, { method: 'POST', body: { reason } }),
      ...done,
    }),
    remove: useMutation({
      mutationFn: () => apiFetch<void>(`${ROOT}/${id}/`, { method: 'DELETE' }),
      ...done,
    }),
    setPhoto: useMutation({
      mutationFn: (b: { view: ChassisPhotoView; file: string }) =>
        apiFetch<Chassis>(`${ROOT}/${id}/photos/`, { method: 'POST', body: b }),
      ...done,
    }),
  }
}

export function useImportChassis() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (b: { file: File; dry_run: boolean; create_missing: boolean }) => {
      const form = new FormData()
      form.set('file', b.file)
      form.set('dry_run', String(b.dry_run))
      form.set('create_missing', String(b.create_missing))
      return apiFetch<ImportReport>(`${ROOT}/import/`, { method: 'POST', body: form })
    },
    onSuccess: (r) => {
      if (r.batch_id) void invalidate()
    },
  })
}

export function useChassisBatches(enabled = true) {
  return useQuery({
    queryKey: ['fleet', 'chassis', 'batches'],
    queryFn: () => apiFetch<ChassisBatch[]>(`${ROOT}/batches/`),
    enabled,
  })
}

export function useRollbackChassisBatch() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<ChassisBatch>(`${ROOT}/batches/${id}/rollback/`, { method: 'POST' }),
    onSuccess: invalidate,
  })
}

/** Downloads the Excel import template. */
export async function downloadChassisTemplate(): Promise<void> {
  const token = await getAuthToken()
  const res = await fetch(apiUrl(`${ROOT}/template/`), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = 'chassis_template.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

// ---- battery history of a vehicle (vehicle profile)

export function useVehicleBatteries(vehicleId: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'vehicle', vehicleId, 'batteries'],
    queryFn: () => apiFetch<VehicleBattery[]>(`/fleet/vehicles/${vehicleId}/batteries/`),
    enabled: !!vehicleId,
  })
}

export function useReplaceBattery(vehicleId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      apiFetch<VehicleBattery>(`/fleet/vehicles/${vehicleId}/replace-battery/`, {
        method: 'POST',
        body,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['fleet', 'vehicle', vehicleId] })
      void qc.invalidateQueries({ queryKey: ['fleet', 'profile'] })
    },
  })
}

/** `CHASSIS_FIELDS_EDITABLE`: may details filled from the chassis list be edited? */
export function useChassisFieldsSetting() {
  return useQuery({
    queryKey: ['fleet', 'chassis', 'settings'],
    queryFn: () => apiFetch<{ fields_editable: boolean }>(`${ROOT}/settings/`),
  })
}

export function useSetChassisFieldsSetting() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (fields_editable: boolean) =>
      apiFetch<{ fields_editable: boolean }>(`${ROOT}/settings/`, {
        method: 'PATCH',
        body: { fields_editable },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['fleet', 'chassis', 'settings'] }),
  })
}
