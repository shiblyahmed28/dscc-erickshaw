import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type { RowProblems } from '@/shared/i18n/rowProblems'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Area = S['Area']
export type AreaBatch = S['AreaBatch']
export type UnlistedArea = S['UnlistedArea']

/** What saving the per-ward text box would do (docs/API.md `bulk-text`). */
export interface TextPlan {
  applied: boolean
  added: { name_en: string; name_bn: string }[]
  renamed: { from_en: string; from_bn: string; name_en: string; name_bn: string }[]
  reactivated: { name_en: string; name_bn: string }[]
  deactivated: { name_en: string; name_bn: string }[]
  unchanged: number
  duplicate_lines: number[]
  invalid_lines: number[]
}

export interface ImportReport {
  rows: number
  create: number
  update: number
  errors: RowProblems[]
  batch_id: string | null
}

export interface AreaFilters {
  q?: string
  ward?: string
  include_inactive?: boolean
}

function useInvalidateAreas() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['geo', 'areas'] })
}

export function useAreas(f: AreaFilters, enabled = true) {
  const params = new URLSearchParams()
  if (f.q) params.set('q', f.q)
  if (f.ward) params.set('ward', f.ward)
  if (f.include_inactive) params.set('include_inactive', '1')
  return useQuery({
    queryKey: ['geo', 'areas', 'list', f],
    queryFn: () => apiFetch<Area[]>(`/geo/areas/?${params.toString()}`),
    enabled,
  })
}

export interface AreaBody {
  ward_id?: string
  name_en?: string
  name_bn?: string
  aliases?: string[]
  op_zone_override_id?: string | null
  is_active?: boolean
}

export function useSaveArea(id: string | null) {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (body: AreaBody) =>
      id
        ? apiFetch<Area>(`/geo/areas/${id}/`, { method: 'PATCH', body })
        : apiFetch<Area>('/geo/areas/', { method: 'POST', body }),
    onSuccess: invalidate,
  })
}

/** Updates any area (zone override, active flag, names) by id. */
export function useUpdateArea() {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (b: { id: string; body: AreaBody }) =>
      apiFetch<Area>(`/geo/areas/${b.id}/`, { method: 'PATCH', body: b.body }),
    onSuccess: invalidate,
  })
}

export function useWardAreaText(wardId: string | null) {
  return useQuery({
    queryKey: ['geo', 'areas', 'text', wardId],
    queryFn: () => apiFetch<{ text: string }>(`/geo/wards/${wardId}/areas/text/`),
    enabled: !!wardId,
    gcTime: 0,
  })
}

export function useWardAreaTextSubmit(wardId: string | null) {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (b: { text: string; apply: boolean }) =>
      apiFetch<TextPlan>(`/geo/wards/${wardId}/areas/bulk-text/`, { method: 'POST', body: b }),
    onSuccess: (plan) => {
      if (plan.applied) void invalidate()
    },
  })
}

export function useImportAreas() {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (b: { file: File; dry_run: boolean }) => {
      const form = new FormData()
      form.set('file', b.file)
      form.set('dry_run', String(b.dry_run))
      return apiFetch<ImportReport>('/geo/areas/import/', { method: 'POST', body: form })
    },
    onSuccess: (r) => {
      if (r.batch_id) void invalidate()
    },
  })
}

export function useAreaBatches(enabled = true) {
  return useQuery({
    queryKey: ['geo', 'areas', 'batches'],
    queryFn: () => apiFetch<AreaBatch[]>('/geo/areas/batches/'),
    enabled,
  })
}

export function useRollbackBatch() {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<AreaBatch>(`/geo/areas/batches/${id}/rollback/`, { method: 'POST' }),
    onSuccess: invalidate,
  })
}

/** Downloads the Excel import template. */
export async function downloadAreaTemplate(): Promise<void> {
  const token = await getAuthToken()
  const res = await fetch(apiUrl('/geo/areas/template/'), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = 'areas_template.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

export function useUnlistedAreas(status: string, enabled = true) {
  return useQuery({
    queryKey: ['geo', 'areas', 'unlisted', status],
    queryFn: () => apiFetch<UnlistedArea[]>(`/geo/areas/unlisted/?status=${status}`),
    enabled,
  })
}

export function useAddUnlisted(id: string) {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: (b: { ward: string; name_en: string; name_bn: string }) =>
      apiFetch<Area>(`/geo/areas/unlisted/${id}/add/`, { method: 'POST', body: b }),
    onSuccess: invalidate,
  })
}

export function useDismissUnlisted(id: string) {
  const invalidate = useInvalidateAreas()
  return useMutation({
    mutationFn: () =>
      apiFetch<UnlistedArea>(`/geo/areas/unlisted/${id}/dismiss/`, { method: 'POST' }),
    onSuccess: invalidate,
  })
}
