import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext } from 'react'
import type { LicenceApp } from '@/features/licenceApps/api/licenceAppApi'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Speedometer = S['Speedometer']
export type FormOptions = S['ManufacturerFormOptions']

export type SectionName = 'company' | 'owners' | 'model' | 'quota'

/** Whose application a form belongs to: the citizen's (X5.1) or the company's own in the
 * manufacturer portal (X5.3). */
export interface FormTarget {
  optionsUrl: string
  applications: string
  key: string[]
}
export const CITIZEN_TARGET: FormTarget = {
  optionsUrl: '/citizen/manufacturer-options/',
  applications: '/citizen/licence-applications/',
  key: ['citizen'],
}
export const PORTAL_TARGET: FormTarget = {
  optionsUrl: '/manufacturing/portal/applications/options/',
  applications: '/manufacturing/portal/applications/',
  key: ['portal'],
}
export const FormTargetContext = createContext<FormTarget>(CITIZEN_TARGET)

const ROOT = '/manufacturing/speedometers/'

/** What the applicant's form offers (X5.1): the BUET list and the limits from the settings. */
export function useManufacturerOptions(enabled = true) {
  const target = useContext(FormTargetContext)
  return useQuery({
    queryKey: [...target.key, 'manufacturer-options'],
    queryFn: () => apiFetch<FormOptions>(target.optionsUrl),
    enabled,
  })
}

/** Save one section of one's own application. */
export function useSaveSection(applicationId: string) {
  const qc = useQueryClient()
  const target = useContext(FormTargetContext)
  return useMutation({
    mutationFn: ({ name, values }: { name: SectionName; values: Record<string, unknown> }) =>
      apiFetch<LicenceApp>(`${target.applications}${applicationId}/form/`, {
        method: 'PUT',
        body: { sections: { [name]: values } },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: target.key }),
  })
}

export function useSpeedometers() {
  return useQuery({ queryKey: ['speedometers'], queryFn: () => listAll<Speedometer>(ROOT) })
}

export type SpeedometerInput = Omit<Speedometer, 'id' | 'certificate_name' | 'is_active'>

export function useSpeedometerActions() {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['speedometers'] })
  const create = useMutation({
    mutationFn: (body: SpeedometerInput) => apiFetch<Speedometer>(ROOT, { method: 'POST', body }),
    onSuccess: done,
  })
  const update = useMutation({
    mutationFn: ({ id, ...body }: Partial<Speedometer> & { id: string }) =>
      apiFetch<Speedometer>(`${ROOT}${id}/`, { method: 'PATCH', body }),
    onSuccess: done,
  })
  return { create, update }
}

export type IssuePreview = S['ManufacturerIssue']

const issueUrl = (applicationId: string) => `/manufacturing/applications/${applicationId}/issue/`

/** X5.2: what an approved, paid application will become (``manufacturer.issue_licence``). */
export function useIssuePreview(applicationId: string) {
  return useQuery({
    queryKey: ['manufacturer-issue', applicationId],
    queryFn: () => apiFetch<IssuePreview>(issueUrl(applicationId)),
  })
}

export function useIssue(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { login_email: string; quota: number | null }) =>
      apiFetch<IssuePreview>(issueUrl(applicationId), { method: 'POST', body }),
    onSuccess: () => qc.invalidateQueries(),
  })
}
