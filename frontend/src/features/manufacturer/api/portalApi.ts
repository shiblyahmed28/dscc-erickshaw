import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { actAsHeaders } from '@/shared/api/actAs'
import { apiFetch, apiUrl, getAuthToken } from '@/shared/api/client'
import type { BatteryForm } from '@/features/chassis/types'
import type { RowProblems } from '@/shared/i18n/rowProblems'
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
  /** X16: false while DSCC waives the part numbers and the plate photo (absent: required). */
  components_required?: boolean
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
  speedometer_no: string
  /** AVAILABLE, RESERVED, USED or BLOCKED. */
  status: string
  /** X5.4: frozen by repeated failed checks or a duplicate number; DSCC unfreezes it. */
  frozen: boolean
  sales: PortalSale[]
}

export type SaleMethod = 'CODE' | 'NID'

export interface PortalSale {
  id: string
  method: SaleMethod
  dealer_name: string
  sold_on: string
  invoice_no: string
  buyer_nid: string
  code_count: number
  is_current: boolean
}

export interface SaleInput {
  method: SaleMethod
  dealer_name: string
  sold_on: string
  invoice_no: string
  buyer_nid?: string
}

/** The one answer that carries the sale code: it cannot be asked for again. */
export interface SaleResult {
  chassis: PortalChassis
  sale_code: string
  file_name: string
  invoice_pdf: string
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
  errors: RowProblems[]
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
  speedometer_no: string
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

export function usePortalChassis(approval: string, search = '', page = 1) {
  const qs = new URLSearchParams({ page: String(page) })
  if (approval) qs.set('approval_status', approval)
  if (search.trim()) qs.set('q', search.trim())
  return useQuery({
    queryKey: ['portal', 'chassis', approval, search.trim(), page],
    queryFn: () => apiFetch<Page<PortalChassis>>(`${ROOT}/chassis/?${qs.toString()}`),
    placeholderData: keepPreviousData,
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
    speedometer_no: f.speedometer_no,
    ...(battery ? { battery: batteryBody(battery) } : {}),
  }
}

export function useSaveChassis(id?: string) {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { form: ChassisInput; battery: BatteryForm | null; platePhoto?: string }) =>
      apiFetch<PortalChassis>(id ? `${ROOT}/chassis/${id}/` : `${ROOT}/chassis/`, {
        method: id ? 'PATCH' : 'POST',
        // the plate photo comes with a new chassis; later ones use the photo upload
        body: {
          ...body(v.form, v.battery),
          ...(v.platePhoto ? { plate_photo: v.platePhoto } : {}),
        },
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

export function useRecordSale(id: string) {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: SaleInput) =>
      apiFetch<SaleResult>(`${ROOT}/chassis/${id}/sale/`, { method: 'POST', body: v }),
    onSuccess: done,
    // the answer holds the sale code: never keep it in the query cache
    gcTime: 0,
  })
}

export function useNewSaleCode(id: string) {
  const done = useRefresh()
  return useMutation({
    mutationFn: () => apiFetch<SaleResult>(`${ROOT}/chassis/${id}/sale-code/`, { method: 'POST' }),
    onSuccess: done,
    gcTime: 0,
  })
}

/** Saves a base64 PDF the server made for this answer only. */
export function savePdf(base64: string, name: string): void {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))
  saveBlob(new Blob([bytes], { type: 'application/pdf' }), name)
}

function saveBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

/** The current sale invoice again (without the code). */
export async function downloadInvoice(id: string, name: string): Promise<void> {
  const token = await getAuthToken()
  const path = `${ROOT}/chassis/${id}/sale-invoice/`
  const res = await fetch(apiUrl(path), {
    headers: { ...actAsHeaders(path), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  if (!res.ok) throw new Error(String(res.status))
  saveBlob(await res.blob(), name)
}

export function useSubmit() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (v: { chassis?: string[]; batch?: string }) =>
      apiFetch<{ submitted: number }>(`${ROOT}/chassis/submit/`, { method: 'POST', body: v }),
    onSuccess: done,
  })
}

export function usePortalBatches(page = 1) {
  return useQuery({
    queryKey: ['portal', 'batches', page],
    queryFn: () => apiFetch<Page<PortalBatch>>(`${ROOT}/batches/?page=${page}`),
    placeholderData: keepPreviousData,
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
