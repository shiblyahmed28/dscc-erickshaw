import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { LicenceApp } from '@/features/licenceApps/api/licenceAppApi'
import { apiFetch } from '@/shared/api/client'
import { listAll } from '@/shared/api/listAll'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Speedometer = S['Speedometer']
export type FormOptions = S['ManufacturerFormOptions']

export type SectionName = 'company' | 'owners' | 'model'

const ROOT = '/manufacturing/speedometers/'

/** What the applicant's form offers (X5.1): the BUET list and the limits from the settings. */
export function useManufacturerOptions(enabled = true) {
  return useQuery({
    queryKey: ['citizen', 'manufacturer-options'],
    queryFn: () => apiFetch<FormOptions>('/citizen/manufacturer-options/'),
    enabled,
  })
}

/** Save one section of the citizen's own application. */
export function useSaveSection(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ name, values }: { name: SectionName; values: Record<string, unknown> }) =>
      apiFetch<LicenceApp>(`/citizen/licence-applications/${applicationId}/form/`, {
        method: 'PUT',
        body: { sections: { [name]: values } },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['citizen', 'licence-apps'] }),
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
