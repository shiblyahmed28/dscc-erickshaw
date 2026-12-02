import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Appointment = S['Appointment']
export type AppointmentPlace = S['AppointmentPlace']
export type AppointmentSlot = S['AppointmentSlot']
export type AppointmentPurpose = S['AppointmentPurposeEnum']
export type OfficerOption = S['AppointmentOfficerOption']
export type ApplicationOptions = S['LicensingApplicationOptions']

export const PURPOSES: AppointmentPurpose[] = ['DL_EXAM', 'SITE_VISIT', 'FACTORY_VISIT']

const ROOT = '/licensing'

export function useAppointments(filters: { application?: string; mine?: boolean; from?: string }) {
  const p = new URLSearchParams()
  if (filters.application) p.set('application', filters.application)
  if (filters.mine) p.set('mine', '1')
  if (filters.from) p.set('from', filters.from)
  return useQuery({
    queryKey: ['appointments', p.toString()],
    queryFn: () => listAll<Appointment>(`${ROOT}/appointments/`, p),
  })
}

export function usePlaces() {
  return useQuery({
    queryKey: ['appointment-places'],
    queryFn: () => listAll<AppointmentPlace>(`${ROOT}/appointment-places/`),
  })
}

export function useSlots(filters: { place?: string; purpose?: string; open?: boolean }, on = true) {
  const p = new URLSearchParams({ from: todayIso() })
  if (filters.place) p.set('place', filters.place)
  if (filters.purpose) p.set('purpose', filters.purpose)
  if (filters.open) p.set('open', '1')
  return useQuery({
    queryKey: ['appointment-slots', p.toString()],
    queryFn: () => listAll<AppointmentSlot>(`${ROOT}/appointment-slots/`, p),
    enabled: on,
  })
}

export function useOfficers(on = true) {
  return useQuery({
    queryKey: ['appointment-officers'],
    queryFn: () => apiFetch<OfficerOption[]>(`${ROOT}/appointment-officers/`),
    enabled: on,
  })
}

export function useApplicationOptions(applicationId: string) {
  return useQuery({
    queryKey: ['licensing-options', applicationId],
    queryFn: () => apiFetch<ApplicationOptions>(`${ROOT}/applications/${applicationId}/options/`),
    enabled: Boolean(applicationId),
  })
}

/** Today's date in Asia/Dhaka, as YYYY-MM-DD. */
export function todayIso(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date())
}

export interface TimeBody {
  slot?: string | null
  date?: string | null
  start_time?: string | null
  end_time?: string | null
  location?: string
}

export function useAppointmentActions() {
  const qc = useQueryClient()
  const done = async () => {
    await qc.invalidateQueries({ queryKey: ['appointments'] })
    await qc.invalidateQueries({ queryKey: ['appointment-slots'] })
  }
  const post = (path: string, body: unknown) =>
    apiFetch<Appointment>(`${ROOT}/${path}`, { method: 'POST', body })
  return {
    schedule: useMutation({
      mutationFn: (
        body: TimeBody & {
          application: string
          purpose: string
          officers: string[]
          note?: string
        },
      ) => post('appointments/', body),
      onSuccess: done,
    }),
    reschedule: useMutation({
      mutationFn: ({
        id,
        ...body
      }: TimeBody & { id: string; officers?: string[]; reason?: string }) =>
        post(`appointments/${id}/reschedule/`, body),
      onSuccess: done,
    }),
    cancel: useMutation({
      mutationFn: ({ id, reason }: { id: string; reason: string }) =>
        post(`appointments/${id}/cancel/`, { reason }),
      onSuccess: done,
    }),
    outcome: useMutation({
      mutationFn: ({ id, status }: { id: string; status: 'DONE' | 'MISSED' }) =>
        post(`appointments/${id}/outcome/`, { status }),
      onSuccess: done,
    }),
  }
}

export interface BulkSlots {
  place: string
  date_from: string
  date_to: string
  weekdays: number[]
  times: { start: string; end: string }[]
  capacity: number
}

export interface PlaceBody {
  name_bn: string
  name_en: string
  address_bn: string
  address_en: string
  ward: string | null
  purposes: AppointmentPurpose[]
}

export function usePlaceActions() {
  const qc = useQueryClient()
  const done = async () => {
    await qc.invalidateQueries({ queryKey: ['appointment-places'] })
    await qc.invalidateQueries({ queryKey: ['appointment-slots'] })
  }
  return {
    create: useMutation({
      mutationFn: (body: PlaceBody) =>
        apiFetch<AppointmentPlace>(`${ROOT}/appointment-places/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    update: useMutation({
      mutationFn: ({ id, ...body }: PlaceBody & { id: string }) =>
        apiFetch<AppointmentPlace>(`${ROOT}/appointment-places/${id}/`, { method: 'PATCH', body }),
      onSuccess: done,
    }),
    toggle: useMutation({
      mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
        apiFetch<AppointmentPlace>(`${ROOT}/appointment-places/${id}/`, {
          method: 'PATCH',
          body: { is_active },
        }),
      onSuccess: done,
    }),
    bulk: useMutation({
      mutationFn: (body: BulkSlots) =>
        apiFetch<{ created: number }>(`${ROOT}/appointment-slots/bulk/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    close: useMutation({
      mutationFn: (id: string) =>
        apiFetch(`${ROOT}/appointment-slots/${id}/close/`, { method: 'POST' }),
      onSuccess: done,
    }),
    reopen: useMutation({
      mutationFn: (id: string) =>
        apiFetch(`${ROOT}/appointment-slots/${id}/reopen/`, { method: 'POST' }),
      onSuccess: done,
    }),
  }
}
