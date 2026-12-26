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
