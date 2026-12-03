import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { CaseDriver, CasePerson, CaseOptions, BiLabel, SubjectHit } from './enforcementApi'

export type AccidentStatus = 'REPORTED' | 'UNDER_INVESTIGATION' | 'CLOSED' | 'FORWARDED'
export type PersonRole = 'DRIVER' | 'PASSENGER' | 'PEDESTRIAN' | 'OTHER'
export type Injury = 'NONE' | 'MINOR' | 'SERIOUS' | 'DEATH'

export const PERSON_ROLES: PersonRole[] = ['DRIVER', 'PASSENGER', 'PEDESTRIAN', 'OTHER']
export const INJURIES: Injury[] = ['NONE', 'MINOR', 'SERIOUS', 'DEATH']

export interface AccidentVehicle {
  id: string
  vehicle_id: string | null
  label: BiLabel
  description: string
  owner: CasePerson | null
  driver: CasePerson | null
}

export interface AccidentPerson {
  id: string
  person_id: string | null
  name_bn: string
  name_en: string
  mobile: string
  nid: string
  role: PersonRole
  injury: Injury
  note: string
}

export interface Accident {
  id: string
  accident_no: string
  accident_date: string
  accident_time: string | null
  police_station: string
  ward_number: number | null
  location_bn: string
  location_en: string
  description_bn: string
  description_en: string
  status: AccidentStatus
  vehicles: AccidentVehicle[]
  people: AccidentPerson[]
  files: { id: string; file_id: string; file_name: string; sha256: string }[]
  injured_count: number
  moves: AccidentStatus[]
  reported_by_name: string
  reported_at: string
  resolved_at: string | null
  resolved_by_name: string
  resolution_note: string
  is_closed: boolean
}

export interface AccidentBody {
  police_division_id: string
  accident_date: string
  accident_time: string | null
  location_bn: string
  location_en: string
  description_bn: string
  description_en: string
  police_station: string
  ward_id: string | null
  vehicles: { vehicle_id: string | null; driver_profile_id: string | null; description: string }[]
  people: {
    person_id: string | null
    driver_profile_id: string | null
    name: string
    mobile: string
    role: PersonRole
    injury: Injury
    note: string
  }[]
  file_ids: string[]
}

export interface VehicleInfo {
  vehicle_id: string
  label: BiLabel
  owner: CasePerson | null
  drivers: CaseDriver[]
}

export function useAccidents(page = 1) {
  return useQuery({
    queryKey: ['enforcement', 'accidents', page],
    queryFn: () =>
      apiFetch<{ results: Accident[]; count: number; next: string | null }>(
        `/enforcement/accidents/?page=${page}`,
      ),
    placeholderData: (previous) => previous,
  })
}

export function useAccident(id: string) {
  return useQuery({
    queryKey: ['enforcement', 'accident', id],
    queryFn: () => apiFetch<Accident>(`/enforcement/accidents/${id}/`),
    enabled: Boolean(id),
  })
}

export function useAccidentOptions() {
  return useQuery({
    queryKey: ['enforcement', 'accident-options'],
    queryFn: () => apiFetch<CaseOptions>('/enforcement/accidents/options/'),
  })
}

/** POSTs: a search term may be a NID, which never goes into a URL or a cache key. */
export function useAccidentSearch() {
  return useMutation({
    mutationFn: ({ q, byNid }: { q: string; byNid: boolean }) =>
      apiFetch<{ results: SubjectHit[] }>('/enforcement/accidents/search/', {
        method: 'POST',
        body: { q, by_nid: byNid },
      }),
  })
}

export function useVehicleInfo() {
  return useMutation({
    mutationFn: ({ vehicleId, on }: { vehicleId: string; on: string }) =>
      apiFetch<VehicleInfo>('/enforcement/accidents/vehicle-info/', {
        method: 'POST',
        body: { vehicle_id: vehicleId, on },
      }),
  })
}

export function useRecordAccident() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ body, key }: { body: AccidentBody; key: string }) =>
      apiFetch<Accident>('/enforcement/accidents/', {
        method: 'POST',
        body,
        headers: { 'Idempotency-Key': key },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['enforcement'] }),
  })
}

export function useAccidentActions(id: string) {
  const client = useQueryClient()
  const refresh = () => client.invalidateQueries({ queryKey: ['enforcement'] })
  const move = useMutation({
    mutationFn: ({ status, note }: { status: AccidentStatus; note: string }) =>
      apiFetch<Accident>(`/enforcement/accidents/${id}/status/`, {
        method: 'POST',
        body: { status, note },
      }),
    onSuccess: refresh,
  })
  const attach = useMutation({
    mutationFn: (fileId: string) =>
      apiFetch<Accident>(`/enforcement/accidents/${id}/attach-files/`, {
        method: 'POST',
        body: { file_ids: [fileId] },
      }),
    onSuccess: refresh,
  })
  return { move, attach }
}

export interface History {
  cases: {
    id: string
    case_no: string
    on: string
    offence_bn: string
    offence_en: string
    amount: string
    status: 'FILED' | 'SETTLED' | 'FORWARDED_TO_COURT' | 'WITHDRAWN'
    invoice_status: string
    balance: string
  }[]
  accidents: {
    id: string
    accident_no: string
    on: string
    place_bn: string
    place_en: string
    status: AccidentStatus
  }[]
  case_count: number
  accident_count: number
  unpaid_total: string
}

export type HistorySubject = { vehicle: string } | { person: string } | { licence: string }

export function useHistory(subject: HistorySubject, enabled: boolean) {
  const [[kind, id] = ['', '']] = Object.entries(subject)
  return useQuery({
    queryKey: ['enforcement', 'history', kind, id],
    queryFn: () => apiFetch<History>(`/enforcement/history/?${kind}=${encodeURIComponent(id)}`),
    enabled: enabled && Boolean(id),
  })
}
