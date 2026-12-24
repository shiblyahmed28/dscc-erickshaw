import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import {
  FITNESS_STATES,
  type Booking,
  type CitizenBooking,
  type Dashboard,
  type Division,
  type FitnessState,
  type FleetMap,
  type Paged,
  type Place,
  type Slot,
  type Target,
  type WardLine,
} from '../types'

const ROOT = '/police'

function qs(params: Record<string, string | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v) p.set(k, v)
  return p.toString()
}

function useRefresh() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['police'] })
}

export function useBookings(filters: {
  status?: string
  mine?: boolean
  unassigned?: boolean
  page?: number
}) {
  return useQuery({
    queryKey: ['police', 'bookings', filters],
    queryFn: () =>
      apiFetch<Paged<Booking>>(
        `${ROOT}/bookings/?${qs({
          status: filters.status,
          mine: filters.mine ? '1' : '',
          unassigned: filters.unassigned ? '1' : '',
          page: String(filters.page ?? 1),
        })}`,
      ),
  })
}

type Action = 'confirm' | 'reschedule' | 'cancel' | 'no-show' | 'claim'

export function useBookingAction() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { id: string; action: Action; body?: Target & { reason?: string } }) =>
      apiFetch<Booking>(`${ROOT}/bookings/${v.id}/${v.action}/`, {
        method: 'POST',
        body: v.body ?? {},
      }),
    onSuccess: done,
  })
}

export function useDivisions() {
  return useQuery({
    queryKey: ['police', 'divisions'],
    queryFn: () => apiFetch<Division[]>(`${ROOT}/divisions/`),
  })
}

export function useSaveDivision() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { id?: string; body: Partial<Division> }) =>
      v.id
        ? apiFetch<Division>(`${ROOT}/divisions/${v.id}/`, { method: 'PATCH', body: v.body })
        : apiFetch<Division>(`${ROOT}/divisions/`, { method: 'POST', body: v.body }),
    onSuccess: done,
  })
}

export function useWardMap(enabled = true) {
  return useQuery({
    queryKey: ['police', 'ward-map'],
    queryFn: () => apiFetch<WardLine[]>(`${ROOT}/divisions/ward-map/`),
    enabled,
  })
}

export function useSetWard() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { ward_id: string; division: string; reviewed: boolean }) =>
      apiFetch<WardLine>(`${ROOT}/divisions/ward-map/${v.ward_id}/`, {
        method: 'PUT',
        body: { division: v.division, reviewed: v.reviewed },
      }),
    onSuccess: done,
  })
}

export function usePlaces(division?: string) {
  return useQuery({
    queryKey: ['police', 'places', division ?? ''],
    queryFn: () => apiFetch<Place[]>(`${ROOT}/places/?${qs({ division })}`),
  })
}

export function useSavePlace() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { id?: string; body: Partial<Place> }) =>
      v.id
        ? apiFetch<Place>(`${ROOT}/places/${v.id}/`, { method: 'PATCH', body: v.body })
        : apiFetch<Place>(`${ROOT}/places/`, { method: 'POST', body: v.body }),
    onSuccess: done,
  })
}

export function useSlots(filters: { place?: string; from?: string }) {
  return useQuery({
    queryKey: ['police', 'slots', filters],
    queryFn: () => apiFetch<Slot[]>(`${ROOT}/slots/?${qs(filters)}`),
  })
}

export function usePublishSlots() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (body: {
      place: string
      dates: string[]
      start_time: string
      end_time: string
      capacity: number
    }) => apiFetch<Slot[]>(`${ROOT}/slots/publish/`, { method: 'POST', body }),
    onSuccess: done,
  })
}

export function useCloseSlot() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (id: string) => apiFetch<Slot>(`${ROOT}/slots/${id}/close/`, { method: 'POST' }),
    onSuccess: done,
  })
}

// ---- the dashboard and the fitness map (W6.3)
export function useDashboard() {
  return useQuery({
    queryKey: ['police', 'dashboard'],
    queryFn: () => apiFetch<Dashboard>(`${ROOT}/dashboard/`),
    refetchInterval: 60_000,
  })
}

export function useFleetMap(states: readonly FitnessState[]) {
  const all = states.length === FITNESS_STATES.length
  return useQuery({
    queryKey: ['police', 'map', all ? 'all' : [...states].sort().join(',')],
    queryFn: () =>
      apiFetch<FleetMap>(`${ROOT}/map/${all ? '' : `?state=${[...states].join(',')}`}`),
  })
}

// ---- the citizen's side
export function useCitizenBooking(applicationId: string) {
  return useQuery({
    queryKey: ['police', 'citizen-booking', applicationId],
    queryFn: () => apiFetch<CitizenBooking>(`/citizen/applications/${applicationId}/booking/`),
  })
}

/** The booking changes the application's next step as well ("book a time" → "waiting for the
 * police"), so the citizen's own pages are read again. */
function refreshAfterBooking(qc: QueryClient) {
  void qc.invalidateQueries({ queryKey: ['citizen'] })
  return qc.invalidateQueries({ queryKey: ['police'] })
}

export function useBook(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { slot?: string; dates?: string[]; note?: string }) =>
      apiFetch<Booking>(`/citizen/applications/${applicationId}/booking/`, {
        method: 'POST',
        body,
      }),
    onSuccess: () => refreshAfterBooking(qc),
  })
}

export function useCancelBooking(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<Booking>(`/citizen/applications/${applicationId}/booking/cancel/`, {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: () => refreshAfterBooking(qc),
  })
}
