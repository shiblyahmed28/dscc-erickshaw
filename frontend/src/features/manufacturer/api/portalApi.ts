import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type { BatteryForm } from '@/features/chassis/types'
import { batteryBody } from '@/features/chassis/types'

const ROOT = '/fleet/portal'

export type Approval = 'DRAFT' | 'SUBMITTED' | 'VERIFIED' | 'RETURNED' | 'REJECTED' | 'APPROVED'
export const PHOTO_VIEWS = ['FRONT', 'BACK', 'LEFT', 'RIGHT', 'CHASSIS_PLATE'] as const
export type PhotoView = (typeof PHOTO_VIEWS)[number]

export interface PortalMe {
  id: string
  code: string
  name_bn: string
  name_en: string
  licence_no: string
  licence_valid_to: string | null
  status: 'ACTIVE' | 'SUSPENDED'
  licence_valid: boolean
  licence_days_left: number | null
  seats: number[]
}

export interface PortalModel {
  id: string
  model_name: string
  seats: number
  status: string
  created_at: string
}

export interface PortalChassis {
  id: string
  chassis_no: string
  motor_no: string
  model: string
  manufacture_year: number | null
  colour: string
  seat_capacity: number
  body_type: string
  length_mm: number | null
  width_mm: number | null
  height_mm: number | null
  controller_no: string
  speed_limiter_kmh: string | null
  horn_db: string | null
  speedometer_fitted: boolean | null
  approval_status: Approval
  review_note: string
  batch: string | null
  battery: Record<string, unknown> | null
  photos: { id: string; view: string; file: string }[]
  missing: string[]
}

export interface PortalBatch {
  id: string
  batch_no: string
  source_file_name: string
  status: 'DRAFT' | 'SUBMITTED'
  submitted_at: string | null
  created_at: string
  counts: Partial<Record<Approval, number>>
}

export interface ImportReport {
  rows: number
  create: number
  images: number
  errors: { row: number; problems: string[] }[]
  unmatched_images: string[]
  batch_id: string | null
}

export interface ChassisInput {
  chassis_no: string
  motor_no: string
  model: string
  manufacture_year: string
  colour: string
  body_type: string
  length_mm: string
  width_mm: string
  height_mm: string
  controller_no: string
  speed_limiter_kmh: string
  horn_db: string
  speedometer_fitted: boolean
}

interface Page<T> {
  count: number
  results: T[]
}

function useRefresh() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: ['portal'] })
  }
}

export function usePortalMe() {
  return useQuery({ queryKey: ['portal', 'me'], queryFn: () => apiFetch<PortalMe>(`${ROOT}/me/`) })
}

export function usePortalModels() {
  return useQuery({
    queryKey: ['portal', 'models'],
    queryFn: () => apiFetch<PortalModel[]>(`${ROOT}/models/`),
  })
}

export function useAddModel() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { model_name: string; seats: number }) =>
      apiFetch<PortalModel>(`${ROOT}/models/`, { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function usePortalChassis(approval: string, batch = '') {
  const qs = new URLSearchParams()
  if (approval) qs.set('approval_status', approval)
  if (batch) qs.set('batch', batch)
  return useQuery({
    queryKey: ['portal', 'chassis', approval, batch],
    queryFn: () => apiFetch<Page<PortalChassis>>(`${ROOT}/chassis/?${qs.toString()}`),
  })
}

function body(f: ChassisInput, battery: BatteryForm | null): Record<string, unknown> {
  const num = (v: string) => (v.trim() === '' ? null : Number(v))
  return {
    chassis_no: f.chassis_no,
    motor_no: f.motor_no,
    model: f.model,
    manufacture_year: num(f.manufacture_year),
    colour: f.colour,
    body_type: f.body_type,
    length_mm: num(f.length_mm),
    width_mm: num(f.width_mm),
    height_mm: num(f.height_mm),
    controller_no: f.controller_no,
    speed_limiter_kmh: f.speed_limiter_kmh.trim() === '' ? null : f.speed_limiter_kmh,
    horn_db: f.horn_db.trim() === '' ? null : f.horn_db,
    speedometer_fitted: f.speedometer_fitted,
    ...(battery ? { battery: batteryBody(battery) } : {}),
  }
}

export function useSaveChassis(id?: string) {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { form: ChassisInput; battery: BatteryForm | null }) =>
      apiFetch<PortalChassis>(id ? `${ROOT}/chassis/${id}/` : `${ROOT}/chassis/`, {
        method: id ? 'PATCH' : 'POST',
        body: body(v.form, v.battery),
      }),
    onSuccess: done,
  })
}

export function useDeleteChassis() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (id: string) => apiFetch<void>(`${ROOT}/chassis/${id}/`, { method: 'DELETE' }),
    onSuccess: done,
  })
}

export function useAddPhoto() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { id: string; view: PhotoView; file: string }) =>
      apiFetch<PortalChassis>(`${ROOT}/chassis/${v.id}/photos/`, {
        method: 'POST',
        body: { view: v.view, file: v.file },
      }),
    onSuccess: done,
  })
}

export function useSubmit() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { chassis?: string[]; batch?: string }) =>
      apiFetch<{ submitted: number }>(`${ROOT}/chassis/submit/`, { method: 'POST', body: v }),
    onSuccess: done,
  })
}

export function usePortalBatches() {
  return useQuery({
    queryKey: ['portal', 'batches'],
    queryFn: () => apiFetch<Page<PortalBatch>>(`${ROOT}/batches/`),
  })
}

export function useImportList() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { file: File; images: File | null; dryRun: boolean }) => {
      const form = new FormData()
      form.append('file', v.file)
      if (v.images) form.append('images', v.images)
      form.append('dry_run', v.dryRun ? 'true' : 'false')
      return apiFetch<ImportReport>(`${ROOT}/batches/import/`, { method: 'POST', body: form })
    },
    onSuccess: done,
  })
}

/** Downloads the list template with the limits of this manufacturer. */
export async function downloadTemplate(): Promise<void> {
  const token = await getAuthToken()
  const res = await fetch(apiUrl(`${ROOT}/template/`), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error(String(res.status))
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = 'chassis_list_template.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}
