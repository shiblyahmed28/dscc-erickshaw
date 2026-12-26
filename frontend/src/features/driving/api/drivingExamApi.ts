import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'
import { refreshLicenceWork } from '@/features/licenceApps/api/refresh'

type S = components['schemas']
export type AppointmentSlot = S['AppointmentSlot']

/** What the examiner's screen shows about the exam (X6.2): the attempts, the rules in force and
 * the booking. The applicant is shown in full (ADR-X01): nothing is masked on a staff screen. */
export interface DrivingExamSummary {
  application_id: string
  state: string
  permit_valid: boolean
  attempts_made: number
  max_attempts: number
  attempts_left: number
  retake_wait_days: number
  retake_available_on: string
  can_attempt: boolean
  /** A signed score sheet waits to be recorded: nothing else may happen first (B-153). */
  sheet_waiting?: boolean
  pass_percent: number
  missed_counts_as_attempt: boolean
  appointment: {
    id?: string
    date?: string
    start_time?: string
    end_time?: string
    place_name_bn?: string
    place_name_en?: string
    status?: string
  }
  attempts: {
    id: string
    /** The score sheet it came from; empty for an absence. */
    run_id: string
    attempt_no: number
    outcome: string
    exam_date: string
    signed_at: string
    details: Record<string, unknown>
  }[]
  last_outcome: string
}

/** The driving applications the examiner may reach — the ones waiting for a time or a result. */
export interface DrivingExamRow {
  id: string
  application_no: string
  state: string
  applicant_name: string
}

const ROOT = '/driving/exam'

export function useDrivingExamList() {
  return useQuery({
    queryKey: ['driving', 'exam', 'list'],
    queryFn: () => apiFetch<{ rows: DrivingExamRow[] }>(`${ROOT}/applications/`),
  })
}

export function useDrivingExamSummary(applicationId: string) {
  return useQuery({
    queryKey: ['driving', 'exam', applicationId],
    queryFn: () => apiFetch<DrivingExamSummary>(`${ROOT}/applications/${applicationId}/`),
    enabled: Boolean(applicationId),
  })
}

/** The open slots of an exam centre, for the booking form. */
export function useExamSlots(place?: string, on = true) {
  const p = new URLSearchParams({ purpose: 'DL_EXAM', open: '1' })
  if (place) p.set('place', place)
  return useQuery({
    queryKey: ['driving', 'exam', 'slots', p.toString()],
    queryFn: () => listAll<AppointmentSlot>('/licensing/appointment-slots/', p),
    enabled: on,
  })
}

export function useDrivingExamActions() {
  const qc = useQueryClient()
  // booking opens the score sheet: what the checklist panel may start changes with the state
  const done = () => refreshLicenceWork(qc)
  const post = (applicationId: string, path: string, body: unknown) =>
    apiFetch<DrivingExamSummary>(`${ROOT}/applications/${applicationId}/${path}`, {
      method: 'POST',
      body,
    })
  return {
    book: useMutation({
      mutationFn: ({ applicationId, slot }: { applicationId: string; slot: string }) =>
        post(applicationId, 'book/', { slot }),
      onSuccess: done,
    }),
    cancel: useMutation({
      mutationFn: ({ applicationId, reason }: { applicationId: string; reason: string }) =>
        post(applicationId, 'cancel/', { reason }),
      onSuccess: done,
    }),
    attempt: useMutation({
      mutationFn: ({ applicationId, run }: { applicationId: string; run: string }) =>
        post(applicationId, 'attempt/', { run }),
      onSuccess: done,
    }),
    absence: useMutation({
      mutationFn: ({
        applicationId,
        appointment,
      }: {
        applicationId: string
        appointment: string
      }) => post(applicationId, 'absence/', { appointment }),
      onSuccess: done,
    }),
  }
}
