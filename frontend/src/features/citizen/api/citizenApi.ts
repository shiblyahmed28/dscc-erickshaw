import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'
import type {
  CitizenApplication,
  CitizenApplicationRow,
  CitizenMe,
  CitizenProfile,
  CitizenStepResponse,
  CitizenTimelineEntry,
  CitizenVehicle,
} from '../types'

const ROOT = '/citizen'
const KEY = ['citizen'] as const

export function useCitizenMe() {
  return useQuery({ queryKey: [...KEY, 'me'], queryFn: () => apiFetch<CitizenMe>(`${ROOT}/me/`) })
}

export type ProfileBody = Record<string, string | number | boolean | null>

export function useLinkProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ProfileBody) =>
      apiFetch<CitizenProfile>(`${ROOT}/me/profile/`, { method: 'PUT', body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useUpdateProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ProfileBody) =>
      apiFetch<CitizenProfile>(`${ROOT}/me/profile/`, { method: 'PATCH', body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useMyApplications() {
  return useQuery({
    queryKey: [...KEY, 'applications'],
    queryFn: () => apiFetch<CitizenApplicationRow[]>(`${ROOT}/applications/`),
  })
}

/** X9.4: what waits for the citizen, for the dashboard card. */
export type ActionItem = components['schemas']['ActionItem']
export function useMyActions() {
  return useQuery({
    queryKey: [...KEY, 'actions'],
    queryFn: () => apiFetch<ActionItem[]>(`${ROOT}/actions/`),
  })
}

export function useCitizenApplication(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, 'application', id],
    queryFn: () => apiFetch<CitizenApplication>(`${ROOT}/applications/${id}/`),
    enabled: !!id,
    refetchOnWindowFocus: false,
  })
}

export interface BasicBody {
  name_bn?: string
  name_en?: string
  mobile?: string
  email?: string
}

/** W5.2: save the basic details; the form-fee invoice is raised and the number comes on payment. */
export function useStartApplication() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { type: 'NEW' | 'REGULARISE'; basic: BasicBody }) =>
      apiFetch<CitizenApplication>(`${ROOT}/applications/`, { method: 'POST', body: b }),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, 'applications'] }),
  })
}

export function useUpdateBasic(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (basic: BasicBody) =>
      apiFetch<CitizenApplication>(`${ROOT}/applications/${id}/basic/`, {
        method: 'PUT',
        body: basic,
      }),
    onSuccess: (app) => qc.setQueryData([...KEY, 'application', id], app),
  })
}

export function useCitizenSaveStep(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { step: string; data: unknown }) =>
      apiFetch<CitizenStepResponse>(`${ROOT}/applications/${id}/steps/${b.step}/`, {
        method: 'PUT',
        body: b.data,
      }),
    onSuccess: (res) => qc.setQueryData([...KEY, 'application', id], res.application),
  })
}

function useApplicationAction(id: string, path: string, body?: unknown) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (override?: unknown) =>
      apiFetch<CitizenApplication>(`${ROOT}/applications/${id}/${path}/`, {
        method: 'POST',
        body: override ?? body,
      }),
    onSuccess: (app) => {
      qc.setQueryData([...KEY, 'application', id], app)
      void qc.invalidateQueries({ queryKey: [...KEY, 'applications'] })
      void qc.invalidateQueries({ queryKey: [...KEY, 'timeline', id] })
      void qc.invalidateQueries({ queryKey: [...KEY, 'vehicles'] })
    },
  })
}

export function useAnswerClarification(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { clarificationId: string; answer: string; fileIds: string[] }) =>
      apiFetch<CitizenApplication>(
        `${ROOT}/applications/${id}/clarifications/${b.clarificationId}/answer/`,
        { method: 'POST', body: { answer: b.answer, file_ids: b.fileIds } },
      ),
    onSuccess: (app) => {
      qc.setQueryData([...KEY, 'application', id], app)
      // the to-do card, the list and the tracker said "answer the question"
      void qc.invalidateQueries({ queryKey: KEY })
    },
  })
}

export function useAddReturnedDocument(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { docType: string; fileId: string }) =>
      apiFetch<CitizenApplication>(`${ROOT}/applications/${id}/documents/`, {
        method: 'POST',
        body: { doc_type: b.docType, file_id: b.fileId },
      }),
    onSuccess: (app) => qc.setQueryData([...KEY, 'application', id], app),
  })
}

export function useResubmitApplication(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (note: string) =>
      apiFetch<CitizenApplication>(`${ROOT}/applications/${id}/resubmit/`, {
        method: 'POST',
        body: { note },
      }),
    onSuccess: (app) => {
      qc.setQueryData([...KEY, 'application', id], app)
      void qc.invalidateQueries({ queryKey: [...KEY, 'applications'] })
      void qc.invalidateQueries({ queryKey: [...KEY, 'timeline', id] })
    },
  })
}

/** "Confirm": waits for the form fee when there is one, otherwise submits. */
export const useConfirmApplication = (id: string) => useApplicationAction(id, 'submit')
export const usePayFormFee = (id: string) => useApplicationAction(id, 'mock-pay-form-fee')
export const useWithdrawApplication = (id: string) => useApplicationAction(id, 'withdraw')

export function useCitizenTimeline(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, 'timeline', id],
    queryFn: () => apiFetch<CitizenTimelineEntry[]>(`${ROOT}/applications/${id}/timeline/`),
    enabled: !!id,
  })
}

/** W5.1: generated from the OpenAPI schema (``TrackerSerializer``). */
export type Tracker = components['schemas']['Tracker']
export type TrackerStep = components['schemas']['TrackerStep']

/** W5.1: stages, the statuses so far and the next action. */
export function useCitizenTracker(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, 'tracker', id],
    queryFn: () => apiFetch<Tracker>(`${ROOT}/applications/${id}/tracker/`),
    enabled: !!id,
  })
}

/** W6.3: start the fitness renewal of one's own vehicle (a new application, FIT-…). */
export function useStartFitnessRenewal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (vehicleId: string) =>
      apiFetch<{ id: string; application_no: string }>(
        `${ROOT}/vehicles/${vehicleId}/fitness-renewal/`,
        { method: 'POST' },
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}

export function useMyVehicles() {
  return useQuery({
    queryKey: [...KEY, 'vehicles'],
    queryFn: () => apiFetch<CitizenVehicle[]>(`${ROOT}/vehicles/`),
  })
}

export interface CitizenVehicleDriver {
  person_id: string
  name_bn: string
  name_en: string
  shift: 'DAY' | 'NIGHT' | 'FULL'
}

/** Who drives one of my vehicles (to ask for one to be removed). */
export function useMyVehicleDrivers(vehicleId: string | undefined) {
  return useQuery({
    queryKey: ['citizen', 'vehicles', vehicleId, 'drivers'],
    queryFn: () => apiFetch<CitizenVehicleDriver[]>(`/citizen/vehicles/${vehicleId}/drivers/`),
    enabled: Boolean(vehicleId),
  })
}
