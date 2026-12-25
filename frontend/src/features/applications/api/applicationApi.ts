import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { GeoCollection } from '@/shared/map/geo'
import { useWizardMode, WIZARD_PATHS } from '../components/WizardMode'
import type { ApprovedModel } from '@/features/vehicles/types'
import type {
  ApplicationDetail,
  ApplicationRow,
  BasicDetails,
  Draft,
  OutsideSystemRow,
  Paginated,
  StepName,
  StepSaveResponse,
  TimelineEvent,
  WizardGarage,
  WizardVehicle,
  WizardZone,
} from '../types'

const ROOT = '/workflow'
export const PAGE_SIZE = 25

function qs(params: Record<string, string | number | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && String(v).trim() !== '') p.set(k, String(v).trim())
  }
  return p.toString()
}

export interface ApplicationFilters {
  q: string
  state: string
  type: string
  zone: string
  flags: string
}
export const EMPTY_FILTERS: ApplicationFilters = { q: '', state: '', type: '', zone: '', flags: '' }

export function useApplications(filters: ApplicationFilters, page: number) {
  return useQuery({
    queryKey: ['applications', 'list', filters, page],
    queryFn: () =>
      apiFetch<Paginated<ApplicationRow>>(
        `${ROOT}/applications/?${qs({ ...filters, page, page_size: PAGE_SIZE })}`,
      ),
    placeholderData: keepPreviousData,
  })
}

export function useApplication(id: string | undefined) {
  return useQuery({
    queryKey: ['applications', 'detail', id],
    queryFn: () => apiFetch<ApplicationDetail>(`${ROOT}/applications/${id}/`),
    enabled: !!id,
  })
}

export function useTimeline(id: string | undefined) {
  return useQuery({
    queryKey: ['applications', 'timeline', id],
    queryFn: () => apiFetch<TimelineEvent[]>(`${ROOT}/applications/${id}/timeline/`),
    enabled: !!id,
  })
}

export function useDrafts(enabled = true) {
  return useQuery({
    queryKey: ['applications', 'drafts'],
    queryFn: () => apiFetch<Draft[]>(`${ROOT}/drafts/?mine=true`),
    enabled,
  })
}

export function useDraft(id: string | undefined) {
  return useQuery({
    queryKey: ['applications', 'draft', id],
    queryFn: () => apiFetch<Draft>(`${ROOT}/drafts/${id}/`),
    enabled: !!id,
    refetchOnWindowFocus: false,
  })
}

export type FormType = 'NEW' | 'REGULARISE'

export interface PayOrderBody {
  order_no: string
  bank_name: string
  bank_branch: string
  order_date: string
}

export type SellBody =
  { method: 'COUNTER'; receipt_no: string } | { method: 'PAY_ORDER'; pay_order: PayOrderBody }

/** W5.2: a draft with the basic details and the invoice of the form fee (no number yet). */
export function useStartDraft() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { type: FormType; basic: BasicDetails }) =>
      apiFetch<Draft>(`${ROOT}/drafts/`, { method: 'POST', body: b }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['applications', 'drafts'] }),
  })
}

/** The counter takes the form fee (cash or pay order); the number is issued. */
export function useSellForm() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; body: SellBody }) =>
      apiFetch<Draft>(`${ROOT}/drafts/${b.id}/sell/`, { method: 'POST', body: b.body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['applications'] }),
  })
}

/** A paper form sold before the system (permission `form.mark_legacy_paid`). */
export function useMarkLegacy() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { type: FormType; basic: BasicDetails; remark: string }) =>
      apiFetch<Draft>(`${ROOT}/drafts/legacy/`, { method: 'POST', body: b }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['applications'] }),
  })
}

export function useFormsOutsideSystem(page: number) {
  return useQuery({
    queryKey: ['applications', 'forms-outside-system', page],
    queryFn: () =>
      apiFetch<Paginated<OutsideSystemRow>>(`/reports/forms-outside-system/?page=${page}`),
  })
}

export function useSaveStep(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { step: StepName; data: unknown }) =>
      apiFetch<StepSaveResponse>(`${ROOT}/drafts/${id}/steps/${b.step}/`, {
        method: 'PUT',
        body: b.data,
      }),
    onSuccess: (res) => {
      qc.setQueryData(['applications', 'draft', id], res.draft)
      void qc.invalidateQueries({ queryKey: ['applications', 'drafts'] })
    },
  })
}

export function useSubmitDraft(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () =>
      apiFetch<ApplicationDetail>(`${ROOT}/drafts/${id}/submit/`, { method: 'POST' }),
    onSuccess: (app) => {
      // the draft is an application now: do not refetch it as a draft (that would be a 404)
      qc.setQueryData<Draft | undefined>(['applications', 'draft', id], (old) =>
        old ? { ...old, state: app.state } : old,
      )
      qc.setQueryData(['applications', 'detail', id], app)
      void qc.invalidateQueries({ queryKey: ['applications', 'list'] })
      void qc.invalidateQueries({ queryKey: ['applications', 'drafts'] })
      void qc.invalidateQueries({ queryKey: ['applications', 'timeline', id] })
    },
  })
}

export function useWithdrawDraft() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { id: string; reason: string }) =>
      apiFetch<Draft>(`${ROOT}/drafts/${b.id}/withdraw/`, {
        method: 'POST',
        body: { reason: b.reason },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['applications'] }),
  })
}

// ------------------------------------------------------------------ wizard lookups

export function useWizardZones() {
  const mode = useWizardMode()
  return useQuery({
    queryKey: ['applications', 'wizard', mode, 'zones'],
    queryFn: () => apiFetch<WizardZone[]>(WIZARD_PATHS[mode].zones),
  })
}

export function useWizardGarages() {
  const mode = useWizardMode()
  return useQuery({
    queryKey: ['applications', 'wizard', mode, 'garages'],
    queryFn: () => apiFetch<WizardGarage[]>(WIZARD_PATHS[mode].garages),
  })
}

export function useWizardModels() {
  const mode = useWizardMode()
  return useQuery({
    queryKey: ['applications', 'wizard', mode, 'models'],
    queryFn: () => apiFetch<ApprovedModel[]>(WIZARD_PATHS[mode].models),
  })
}

export function useWizardWards() {
  const mode = useWizardMode()
  return useQuery({
    queryKey: ['applications', 'wizard', mode, 'wards'],
    queryFn: () => apiFetch<GeoCollection>(WIZARD_PATHS[mode].wards),
    staleTime: 5 * 60_000,
  })
}

export interface ChassisMatch {
  id: string
  chassis_no: string
  motor_no: string
  manufacturer_name_bn: string
  manufacturer_name_en: string
  model: string
  manufacture_year: number | null
  colour: string
  passenger_capacity: number
  status: 'AVAILABLE' | 'RESERVED' | 'USED' | 'BLOCKED'
  selectable: boolean
  /** `CHASSIS_RESERVED`, `CHASSIS_USED` or `CHASSIS_BLOCKED`. */
  reason: string
  /** Officer view (X2.2): approval, sale, buyer, registration and freeze. */
  approval_status: 'DRAFT' | 'SUBMITTED' | 'VERIFIED' | 'RETURNED' | 'REJECTED' | 'APPROVED'
  sold: boolean
  buyer: { person_id: string | null; name_bn: string; name_en: string } | null
  registered: boolean
  vehicle_id: string | null
  frozen: boolean
}

/** What a citizen gets back when the number and sale code match; a miss carries only the one
 * neutral message (X2.2). */
export type ChassisClaim =
  | {
      found: true
      chassis_master_id: string
      claim_token: string
      manufacturer_name_bn: string
      manufacturer_name_en: string
      model: string
    }
  | { found: false; message_bn: string; message_en: string }

/** The citizen's silent check: chassis number and sale code (the body, never the URL). */
export function useClaimChassis() {
  return useMutation({
    mutationFn: (b: { chassis_no: string; sale_code: string }) =>
      apiFetch<ChassisClaim>('/citizen/chassis/', { method: 'POST', body: b }),
  })
}

/** X16: what the citizen's chassis step needs to draw itself (the sale code field, the typed
 * chassis form). Nothing else of the policy is ever sent to a citizen. */
export function useCitizenChassisPolicy() {
  return useQuery({
    queryKey: ['applications', 'wizard', 'citizen', 'chassis-policy'],
    queryFn: () =>
      apiFetch<{ sale_code_required: boolean; manual_allowed: boolean; makers?: string[] }>(
        '/citizen/chassis-policy/',
      ),
    staleTime: 30_000,
  })
}

/** The chassis a person typed because the master does not have it (X16). */
export interface ManualChassis {
  chassis_no: string
  motor_no: string
  manufacturer_name_text: string
  model_name_text: string
  body_colour: string
  manufacture_year: string
  passenger_capacity: string
}

/** The officer's chassis search: four or more characters of a chassis or motor number. */
export function useWizardChassis(term: string, applicationId: string) {
  const q = term.trim()
  return useQuery({
    queryKey: ['applications', 'wizard', 'chassis', q, applicationId],
    queryFn: () =>
      apiFetch<{
        results: ChassisMatch[]
        fields_editable: boolean
        manual_allowed: boolean
        makers?: string[]
      }>(`${WIZARD_PATHS.counter.chassis}?${qs({ q, application: applicationId })}`),
    enabled: q.length >= 4,
  })
}

export function useWizardVehicles(chassis: string) {
  const mode = useWizardMode()
  const term = chassis.trim()
  return useQuery({
    queryKey: ['applications', 'wizard', 'vehicles', term],
    queryFn: () =>
      apiFetch<WizardVehicle[]>(`${ROOT}/wizard/vehicles/?${qs({ chassis_no: term })}`),
    enabled: term.length >= 3 && mode === 'counter', // citizens add a new vehicle only
  })
}

/** The reviewing officer corrects the owner's registration area (R1.3; audited, needs a reason). */
export function useCorrectRegistrationArea(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { area: string; ward: string | null; reason: string }) =>
      apiFetch(`${ROOT}/applications/${applicationId}/registration-area/`, {
        method: 'POST',
        body: b,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['applications'] })
      void qc.invalidateQueries({ queryKey: ['approvals'] })
    },
  })
}
