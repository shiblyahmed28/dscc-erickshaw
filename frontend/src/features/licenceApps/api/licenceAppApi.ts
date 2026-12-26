import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'
import { refreshLicenceWork } from './refresh'

/** X3.2: what the licence application endpoints return (the OpenAPI shape is loose JSON). */
export type LicenceAppType =
  | 'MANUFACTURER_LICENCE'
  | 'MODEL_APPROVAL'
  | 'DRIVING_LICENCE'
  | 'GARAGE_LICENCE'
  | 'LICENCE_RENEWAL'
/** What a citizen may start (the API's create input; a model approval comes from X5). */
export type CitizenLicenceAppType = components['schemas']['LicenceAppCreateInputTypeEnum']
export type Bilingual = { bn: string; en: string }

export interface LicenceAppInvoice {
  id: string
  invoice_no: string
  status: string
  total: string
  codes: string[]
  last_payment?: { payment_no: string; status: string } | null
}
export interface LicenceAppDocument {
  id: string
  key: string
  doc_type: string
  status: 'PENDING' | 'VERIFIED' | 'REJECTED'
  file_id: string | null
  file_name: string
  remarks: string
}
export interface RequiredDoc {
  key: string
  doc_type: string
  required: boolean
  missing: boolean
}
export interface LicenceApp {
  id: string
  type: LicenceAppType
  application_no: string
  state: string
  state_label: Bilingual
  next_action: Bilingual
  created_at: string
  submitted_at: string | null
  form_open: boolean
  can_withdraw: boolean
  sections: Record<string, Record<string, unknown>>
  licence_kind: string
  invoices: LicenceAppInvoice[]
  required_documents: RequiredDoc[]
  documents: LicenceAppDocument[]
  history: { state: string; label: Bilingual; at: string; note: string }[]
  licence: {
    id: string
    licence_no: string
    status: string
    kind?: string
    valid_until?: string | null
    subject?: Bilingual
  } | null
  /** Every licence this application issued: garage and charging are two (B-152). */
  licences?: { id: string; licence_no: string; kind: string }[]
  /** The e-mail the company's portal login was sent to (a manufacturer, once issued). */
  company_login?: string
  /** X5.3: what a company's model approval asks for (empty otherwise). */
  model_change?: '' | 'NEW_MODEL' | 'QUOTA_INCREASE'
  /** X5.3: the company of a manufacturer-portal application, and the model licence a larger
   * quota is asked for. */
  company?: {
    name_bn: string
    name_en: string
    licence_no: string
    target: {
      licence_no: string
      model: Bilingual
      quota_total: number
      quota_used: number
    } | null
  } | null
}
export interface StaffLicenceApp extends LicenceApp {
  /** Warnings kept on the application: a WARN limit, an unreachable hub. */
  flags?: string[]
  applicant: {
    id: string
    name_bn: string
    name_en: string
    nid: string
    mobile: string
    email: string
    address: string
  } | null
  task: {
    id: string
    step_bn: string
    step_en: string
    allow_reject: boolean
    /** The gates of the step that do not hold yet (X7.2: the CRO's decision waits for the
     * site visit and the checklists). */
    gate_failures?: { gate: string; message_bn: string; message_en: string }[]
  } | null
  /** The open steps and the role each waits for, for an officer who has no task here. */
  waiting_for?: { step_bn: string; step_en: string; role_bn: string; role_en: string }[]
}

const CIT = '/citizen/licence-applications/'

export function useMyLicenceApps() {
  return useQuery({
    queryKey: ['citizen', 'licence-apps'],
    queryFn: () => apiFetch<LicenceApp[]>(CIT),
  })
}

export function useMyLicenceApp(id: string) {
  return useQuery({
    queryKey: ['citizen', 'licence-apps', id],
    queryFn: () => apiFetch<LicenceApp>(`${CIT}${id}/`),
    enabled: Boolean(id),
  })
}

export function useStartLicenceApp() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { type: CitizenLicenceAppType; renews?: string }) =>
      apiFetch<LicenceApp>(CIT, { method: 'POST', body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['citizen'] }),
  })
}

/** Documents, submit and withdraw on the citizen's own application. */
export function useLicenceAppActions(id: string) {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['citizen'] })
  const attach = useMutation({
    mutationFn: (documents: Record<string, string[]>) =>
      apiFetch<LicenceApp>(`${CIT}${id}/documents/`, { method: 'POST', body: { documents } }),
    onSuccess: done,
  })
  const submit = useMutation({
    mutationFn: () => apiFetch<LicenceApp>(`${CIT}${id}/submit/`, { method: 'POST' }),
    onSuccess: done,
  })
  const withdraw = useMutation({
    mutationFn: (reason: string) =>
      apiFetch<LicenceApp>(`${CIT}${id}/withdraw/`, { method: 'POST', body: { reason } }),
    onSuccess: done,
  })
  return { attach, submit, withdraw }
}

/** Save one section of one's own application (X6.1's driving form uses it too). */
export function useSaveLicenceSection(applicationId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ name, values }: { name: string; values: Record<string, unknown> }) =>
      apiFetch<LicenceApp>(`${CIT}${applicationId}/form/`, {
        method: 'PUT',
        body: { sections: { [name]: values } },
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['citizen'] }),
  })
}

export function useLicenceAppReview(id: string) {
  return useQuery({
    queryKey: ['licence-apps', 'review', id],
    queryFn: () => apiFetch<StaffLicenceApp>(`/workflow/licence-applications/${id}/`),
    enabled: Boolean(id),
  })
}

export type TaskMove =
  | { kind: 'approve'; comment: string }
  | { kind: 'return'; reason: string }
  | { kind: 'reject'; reason_bn: string; reason_en: string }

/** The officer's moves go through the existing task and document endpoints. */
export function useLicenceAppReviewActions(applicationId: string) {
  const qc = useQueryClient()
  const done = () => refreshLicenceWork(qc)
  const move = useMutation({
    mutationFn: ({ taskId, move }: { taskId: string; move: TaskMove }) => {
      const { kind, ...body } = move
      return apiFetch(`/workflow/approval-tasks/${taskId}/${kind}/`, { method: 'POST', body })
    },
    onSuccess: done,
  })
  const verify = useMutation({
    mutationFn: ({
      docId,
      status,
      remarks = '',
    }: {
      docId: string
      status: 'VERIFIED' | 'REJECTED'
      remarks?: string
    }) =>
      apiFetch(`/workflow/applications/${applicationId}/documents/${docId}/verify/`, {
        method: 'POST',
        body: { status, remarks },
      }),
    onSuccess: done,
  })
  return { move, verify }
}

export const LICENCE_APP_TYPES: LicenceAppType[] = [
  'MANUFACTURER_LICENCE',
  'MODEL_APPROVAL',
  'DRIVING_LICENCE',
  'GARAGE_LICENCE',
  'LICENCE_RENEWAL',
]
