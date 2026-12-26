import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Tariff = S['RideTariff']
export type TariffInput = S['RideTariffInput']
export type Calculation = S['RideCalculation']
export type CalculatorInput = S['RideCalculatorInput']
export type RidePlace = S['RidePlace']
export type PlaceInput = S['RidePlaceInput']
export type RideArea = S['RideArea']
export type AreaInput = S['RideAreaInput']

export interface Paged<T> {
  count: number
  results: T[]
}

export const PAGE_SIZE = 25
const ROOT = '/ride/admin'

// ------------------------------------------------------------------ the tariff
export function useTariffs(page: number) {
  return useQuery({
    queryKey: ['ride', 'tariffs', page],
    queryFn: () => apiFetch<Paged<Tariff>>(`${ROOT}/tariffs/?page=${page}&page_size=${PAGE_SIZE}`),
    placeholderData: keepPreviousData,
  })
}

/** The version in force, on whatever page of the list it is; null when there is none. */
export function useCurrentTariff() {
  return useQuery({
    queryKey: ['ride', 'tariffs', 'in-force'],
    queryFn: async () =>
      (await apiFetch<Paged<Tariff>>(`${ROOT}/tariffs/?in_force=true`)).results[0] ?? null,
  })
}

export function useTariffActions() {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['ride', 'tariffs'] })
  return {
    save: useMutation({
      mutationFn: ({ id, body }: { id: string | null; body: TariffInput }) =>
        id === null
          ? apiFetch<Tariff>(`${ROOT}/tariffs/`, { method: 'POST', body })
          : apiFetch<Tariff>(`${ROOT}/tariffs/${id}/`, { method: 'PATCH', body }),
      onSuccess: done,
    }),
    approve: useMutation({
      // `seen` names the numbers that were on the screen: the server refuses a draft changed since
      mutationFn: (row: Tariff) =>
        apiFetch<Tariff>(`${ROOT}/tariffs/${row.id}/approve/`, {
          method: 'POST',
          body: { seen: row.updated_at },
        }),
      onSettled: done,
    }),
    retire: useMutation({
      mutationFn: (row: Tariff) =>
        apiFetch<Tariff>(`${ROOT}/tariffs/${row.id}/retire/`, { method: 'POST' }),
      onSuccess: done,
    }),
  }
}

/** The live calculator: the fare of the numbers in the form, saved or not. `null` = not ready. */
export function useCalculation(body: CalculatorInput | null) {
  return useQuery({
    queryKey: ['ride', 'calculate', body],
    queryFn: () =>
      apiFetch<Calculation>(`${ROOT}/tariffs/calculate/`, { method: 'POST', body: body ?? {} }),
    enabled: body !== null,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

// ------------------------------------------------------------------ landmarks and areas
export function useRidePlaces() {
  return useQuery({
    queryKey: ['ride', 'places'],
    queryFn: () => apiFetch<RidePlace[]>(`${ROOT}/places/`),
  })
}

export function useRideAreas() {
  return useQuery({
    queryKey: ['ride', 'areas'],
    queryFn: () => apiFetch<RideArea[]>(`${ROOT}/areas/`),
  })
}

function useSave<Body, Row>(what: 'places' | 'areas') {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id: string | null; body: Partial<Body> }) =>
      apiFetch<Row>(id === null ? `${ROOT}/${what}/` : `${ROOT}/${what}/${id}/`, {
        method: id === null ? 'POST' : 'PATCH',
        body,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ride', what] }),
  })
}

export const useSavePlace = () => useSave<PlaceInput, RidePlace>('places')
export const useSaveArea = () => useSave<AreaInput, RideArea>('areas')

// ------------------------------------------------------------------ drivers and riders (RD1.2)
export type RideDriverRow = S['RideDriverRow']
export type RideDriverDetail = S['RideDriverDetail']
export type Rider = S['RideRider']
export type Consent = S['RideOwnerLink']
export const DRIVER_STATUSES = ['PENDING', 'APPROVED', 'SUSPENDED', 'REFUSED'] as const
export type DriverStatus = (typeof DRIVER_STATUSES)[number]
export type DriverAction = 'approve' | 'refuse' | 'suspend' | 'reinstate'
export type RiderAction = 'block' | 'unblock' | 'end-sessions'

export function useRideDrivers(status: DriverStatus, page: number) {
  return useQuery({
    queryKey: ['ride', 'drivers', status, page],
    queryFn: () =>
      apiFetch<Paged<RideDriverRow>>(
        `${ROOT}/drivers/?status=${status}&page=${page}&page_size=${PAGE_SIZE}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useRideDriver(id: string) {
  return useQuery({
    queryKey: ['ride', 'driver', id],
    queryFn: () => apiFetch<RideDriverDetail>(`${ROOT}/drivers/${id}/`),
  })
}

export function useDriverActions(id: string) {
  const qc = useQueryClient()
  const onSettled = () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: ['ride', 'drivers'] }),
      qc.invalidateQueries({ queryKey: ['ride', 'driver', id] }),
    ])
  return {
    decide: useMutation({
      mutationFn: ({ action, reason }: { action: DriverAction; reason: string }) =>
        apiFetch(`${ROOT}/drivers/${id}/${action}/`, { method: 'POST', body: { reason } }),
      onSettled,
    }),
    unlink: useMutation({
      mutationFn: (body: { link_id: string; reason: string }) =>
        apiFetch(`${ROOT}/drivers/${id}/unlink/`, { method: 'POST', body }),
      onSettled,
    }),
  }
}

/** The mobile number travels in the body, never in the address. */
export function useRiders(search: { mobile?: string; status?: string }, page: number) {
  return useQuery({
    queryKey: ['ride', 'riders', search, page],
    queryFn: () =>
      apiFetch<Paged<Rider>>(`${ROOT}/riders/search/?page=${page}&page_size=${PAGE_SIZE}`, {
        method: 'POST',
        body: search,
      }),
    placeholderData: keepPreviousData,
    retry: false,
  })
}

export function useRiderAction() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, action, reason }: { id: string; action: RiderAction; reason: string }) =>
      apiFetch(`${ROOT}/riders/${id}/${action}/`, { method: 'POST', body: { reason } }),
    onSettled: () => qc.invalidateQueries({ queryKey: ['ride', 'riders'] }),
  })
}

/** Who may drive one e-rickshaw in the app: the owner's own list, or the officer's. */
export function useConsents(vehicleId: string, portal: 'citizen' | 'officer') {
  const qc = useQueryClient()
  const url =
    portal === 'citizen'
      ? `/citizen/vehicles/${vehicleId}/ride-drivers/`
      : `${ROOT}/vehicles/${vehicleId}/drivers/`
  const queryKey = ['ride', 'consents', portal, vehicleId]
  return {
    list: useQuery({ queryKey, queryFn: () => apiFetch<Consent[]>(url) }),
    end: useMutation({
      mutationFn: ({ id, reason }: { id: string; reason: string }) =>
        portal === 'citizen'
          ? apiFetch(`${url}${id}/`, { method: 'DELETE' })
          : apiFetch(url, { method: 'POST', body: { link_id: id, reason } }),
      onSettled: () => qc.invalidateQueries({ queryKey }),
    }),
  }
}
