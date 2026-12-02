import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type {
  ApprovedModel,
  Duplicate,
  Manufacturer,
  Paginated,
  PhotoView,
  Shift,
  VehicleBody,
  VehicleDetail,
  VehicleRow,
} from '../types'

export const PAGE_SIZE = 25
const ROOT = '/fleet'

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

export interface VehicleFilters {
  q: string
  status: '' | 'DRAFT' | 'REGISTERED'
  capacity: '' | '2' | '4'
  zone: string
}
export const EMPTY_FILTERS: VehicleFilters = { q: '', status: '', capacity: '', zone: '' }

export function useVehicles(filters: VehicleFilters, page: number) {
  return useQuery({
    queryKey: ['fleet', 'vehicles', filters, page],
    queryFn: () =>
      apiFetch<Paginated<VehicleRow>>(
        `${ROOT}/vehicles/?${qs({ ...filters, page, page_size: PAGE_SIZE })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useVehicle(id: string | undefined) {
  return useQuery({
    queryKey: ['fleet', 'vehicle', id],
    queryFn: () => apiFetch<VehicleDetail>(`${ROOT}/vehicles/${id}/`),
    enabled: !!id,
  })
}

/** Live duplicate check for the form: runs only when a value was typed. */
export function useDuplicates(chassis: string, motor: string, exclude?: string) {
  const enabled = chassis.trim().length > 0 || motor.trim().length > 0
  return useQuery({
    queryKey: ['fleet', 'duplicates', chassis, motor, exclude ?? ''],
    queryFn: () =>
      apiFetch<{ duplicates: Duplicate[] }>(
        `${ROOT}/vehicles/check-duplicates/?${qs({ chassis_no: chassis, motor_no: motor, exclude })}`,
      ),
    enabled,
    staleTime: 10_000,
  })
}

function useInvalidate() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['fleet'] })
}

/** A new vehicle names an approved chassis (``chassis_master``) and nothing typed; a migrated one
 * (``acquired_by: 'MIGRATION'``) types its numbers (X2 audit). */
export interface CreateVehicleBody extends Partial<VehicleBody> {
  owner_person: string
  acquired_by?: 'NEW' | 'MIGRATION'
  chassis_master?: string
}

export function useCreateVehicle() {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: CreateVehicleBody) =>
      apiFetch<VehicleDetail>(`${ROOT}/vehicles/`, { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

export function useUpdateVehicle(id: string) {
  const invalidate = useInvalidate()
  return useMutation({
    mutationFn: (body: Partial<VehicleBody> & { reason?: string }) =>
      apiFetch<VehicleDetail>(`${ROOT}/vehicles/${id}/`, { method: 'PATCH', body }),
    onSuccess: invalidate,
  })
}

export function useVehicleActions(id: string) {
  const invalidate = useInvalidate()
  const post = <T>(path: string, body: unknown) =>
    apiFetch<T>(`${ROOT}/vehicles/${id}/${path}`, { method: 'POST', body })
  const done = { onSuccess: invalidate }
  return {
    setPhoto: useMutation({
      mutationFn: (b: { view: PhotoView; file_id: string }) => post('photos/', b),
      ...done,
    }),
    assignDriver: useMutation({
      mutationFn: (b: { driver_person: string; shift: Shift; start?: string }) =>
        post<VehicleDetail>('assign-driver/', b),
      ...done,
    }),
    endAssignment: useMutation({
      mutationFn: (b: { assignment: string; reason: string }) =>
        post<VehicleDetail>('end-assignment/', b),
      ...done,
    }),
    assignGarage: useMutation({
      mutationFn: (b: { garage: string; primary: boolean }) =>
        post<VehicleDetail>('assign-garage/', b),
      ...done,
    }),
  }
}

export function useManufacturers(enabled = true) {
  return useQuery({
    queryKey: ['fleet', 'manufacturers'],
    queryFn: () => apiFetch<Manufacturer[]>(`${ROOT}/manufacturers/`),
    enabled,
    staleTime: 60_000,
  })
}

export function useModels(status = '', enabled = true) {
  return useQuery({
    enabled,
    queryKey: ['fleet', 'models', status],
    queryFn: () => apiFetch<ApprovedModel[]>(`${ROOT}/models/?${qs({ status })}`),
    staleTime: 60_000,
    retry: false,
  })
}

export function useMasterActions() {
  const invalidate = useInvalidate()
  const done = { onSuccess: invalidate }
  return {
    createManufacturer: useMutation({
      mutationFn: (b: Record<string, unknown>) =>
        apiFetch<Manufacturer>(`${ROOT}/manufacturers/`, { method: 'POST', body: b }),
      ...done,
    }),
    updateManufacturer: useMutation({
      mutationFn: (b: { id: string; body: Record<string, unknown> }) =>
        apiFetch<Manufacturer>(`${ROOT}/manufacturers/${b.id}/`, { method: 'PATCH', body: b.body }),
      ...done,
    }),
    createModel: useMutation({
      mutationFn: (b: Record<string, unknown>) =>
        apiFetch<ApprovedModel>(`${ROOT}/models/`, { method: 'POST', body: b }),
      ...done,
    }),
    withdrawModel: useMutation({
      mutationFn: (b: { id: string; reason: string }) =>
        apiFetch<ApprovedModel>(`${ROOT}/models/${b.id}/withdraw/`, {
          method: 'POST',
          body: { reason: b.reason },
        }),
      ...done,
    }),
  }
}
