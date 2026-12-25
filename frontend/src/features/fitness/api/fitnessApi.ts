import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { ChipCheck } from '@/features/tags/api/tagsApi'
import { apiFetch } from '@/shared/api/client'
import type {
  Certificate,
  Checklist,
  ChecklistInput,
  CitizenInspection,
  Inspection,
  InspectionContext,
  InspectionKind,
  VerificationKey,
  Paged,
  ResultInput,
} from '../types'

const ROOT = '/compliance'

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v) !== '') p.set(k, String(v))
  }
  return p.toString()
}

export function useInspections(filters: { open?: boolean; vehicle?: string }, page: number) {
  return useQuery({
    queryKey: ['fitness', 'inspections', filters, page],
    queryFn: () =>
      apiFetch<Paged<Inspection>>(
        `${ROOT}/inspections/?${qs({ open: filters.open ? '1' : '', vehicle: filters.vehicle, page })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useInspection(id: string | undefined) {
  return useQuery({
    queryKey: ['fitness', 'inspection', id],
    queryFn: () => apiFetch<Inspection>(`${ROOT}/inspections/${id}/`),
    enabled: !!id,
    refetchOnWindowFocus: false,
  })
}

export function useChecklists() {
  return useQuery({
    queryKey: ['fitness', 'checklists'],
    queryFn: () => apiFetch<Checklist[]>(`${ROOT}/checklists/`),
  })
}

export function useCreateChecklist() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (b: ChecklistInput) =>
      apiFetch<Checklist>(`${ROOT}/checklists/`, { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useInspectionContext(id: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ['fitness', 'inspection-context', id],
    queryFn: () => apiFetch<InspectionContext>(`${ROOT}/inspections/${id}/context/`),
    enabled: !!id && enabled,
    refetchOnWindowFocus: false,
  })
}

export function useSaveVerification(id: string) {
  const qc = useQueryClient()
  return useMutation({
    // one after another, so an older answer never overwrites a newer one
    scope: { id: `inspection-verification-${id}` },
    mutationFn: (b: {
      verification?: Partial<Record<VerificationKey, boolean>>
      serial_matches?: Record<string, boolean>
      notes?: string
    }) =>
      apiFetch<Inspection>(`${ROOT}/inspections/${id}/verification/`, { method: 'PUT', body: b }),
    onSuccess: async (data) => {
      qc.setQueryData(['fitness', 'inspection', id], data)
      await qc.invalidateQueries({ queryKey: ['fitness', 'inspection-context', id] })
    },
  })
}

export function useCertificates(
  filters: { status?: string; vehicle?: string; enabled?: boolean },
  page = 1,
) {
  return useQuery({
    queryKey: ['fitness', 'certificates', filters, page],
    queryFn: () =>
      apiFetch<Paged<Certificate>>(
        `${ROOT}/certificates/?${qs({ status: filters.status, vehicle: filters.vehicle, page })}`,
      ),
    enabled: filters.enabled ?? true,
    placeholderData: keepPreviousData,
  })
}

function useInvalidate() {
  const qc = useQueryClient()
  return async () => {
    await qc.invalidateQueries({ queryKey: ['fitness'] })
    await qc.invalidateQueries({ queryKey: ['approvals'] })
  }
}

export function useStartInspection() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (b: { vehicle: string; kind: InspectionKind; application_id?: string | null }) =>
      apiFetch<Inspection>(`${ROOT}/inspections/`, { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useSaveResults(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (results: ResultInput[]) =>
      apiFetch<Inspection>(`${ROOT}/inspections/${id}/results/`, {
        method: 'PUT',
        body: { results },
      }),
    onSuccess: done,
  })
}

export function useCompleteInspection(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: () =>
      apiFetch<Inspection>(`${ROOT}/inspections/${id}/complete/`, { method: 'POST' }),
    onSuccess: done,
  })
}

/** X13.2: the inspector taps the chassis chip; the server judges the tap and keeps the result. */
export function useChipCheck(id: string) {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (url: string) =>
      apiFetch<ChipCheck>(`${ROOT}/inspections/${id}/chip-check/`, {
        method: 'POST',
        body: { url },
      }),
    onSuccess: done,
  })
}

export function useReinspect() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (inspectionId: string) =>
      apiFetch<Inspection>(`${ROOT}/inspections/${inspectionId}/reinspect/`, { method: 'POST' }),
    onSuccess: done,
  })
}

export function useCertificateAction() {
  const done = useInvalidate()
  return useMutation({
    mutationFn: (b: { id: string; action: 'countersign' | 'refuse' | 'revoke'; reason?: string }) =>
      apiFetch<Certificate>(`${ROOT}/certificates/${b.id}/${b.action}/`, {
        method: 'POST',
        body: b.reason === undefined ? {} : { reason: b.reason },
      }),
    onSuccess: done,
  })
}

/** Opens a 5-minute link to a generated PDF in a new tab. */
export async function openPdf(path: string): Promise<void> {
  // the tab is opened at once, inside the click, so a phone browser does not block it; it is sent
  // to the link when the link arrives
  const tab = window.open('', '_blank')
  if (tab) tab.opener = null
  try {
    const link = await apiFetch<{ url: string }>(path)
    if (tab) tab.location.href = link.url
    else window.open(link.url, '_blank', 'noopener')
  } catch (e) {
    tab?.close()
    throw e
  }
}
export const certificatePdf = (id: string) => openPdf(`${ROOT}/certificates/${id}/pdf/`)
export const defectNoticePdf = (id: string) => openPdf(`${ROOT}/inspections/${id}/defect-notice/`)

export function useCitizenInspection(applicationId: string) {
  return useQuery({
    queryKey: ['citizen', 'inspection', applicationId],
    queryFn: () =>
      apiFetch<CitizenInspection>(`/citizen/applications/${applicationId}/inspection/`),
  })
}
export const citizenDefectNotice = (applicationId: string) =>
  openPdf(`/citizen/applications/${applicationId}/inspection/defect-notice/`)
