export type StepName = 'owner' | 'vehicle' | 'zone_garage' | 'drivers' | 'documents' | 'declaration'

export const STEP_ORDER: StepName[] = [
  'owner',
  'vehicle',
  'zone_garage',
  'drivers',
  'documents',
  'declaration',
]

import type { ApplicationState } from './states'

export type { ApplicationState }

export type FlagCode =
  | 'DUPLICATE_CHASSIS'
  | 'DUPLICATE_MOTOR'
  | 'OVER_NID_LIMIT'
  | 'NID_UNVERIFIED'
  | 'AGE_CHECK'
  | 'QUOTA_FULL'
  | 'MISSING_FITNESS'
  | 'CITIZEN_LINK_UNVERIFIED'
  | 'NID_MISSING'
  | 'CHASSIS_NOT_IN_MASTER'
  | 'CHASSIS_UNAVAILABLE'
  | 'FORM_FEE_OUTSIDE_SYSTEM'
  | 'DOCUMENT_BLURRY'
  | 'HUB_UNAVAILABLE'

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface Issue {
  code: string
  field: string
  message_bn: string
  message_en: string
  data?: Record<string, unknown>
}

export interface Warning {
  flag: FlagCode
  message_bn: string
  message_en: string
}

export interface StepInfo {
  saved: boolean
  valid: boolean
  errors: Issue[]
  warnings: Warning[]
}

export interface ApplicationRow {
  id: string
  application_no: string
  type: 'NEW' | 'REGULARISE'
  channel: string
  state: ApplicationState
  flags: FlagCode[]
  op_zone: string | null
  op_zone_code: string | null
  colour_hex: string | null
  registration_area: string | null
  registration_area_name_en: string
  registration_area_name_bn: string
  registration_ward: string | null
  registration_ward_number: number | null
  registration_ward_overridden: boolean
  owner_name_bn: string
  owner_name_en: string
  chassis_no: string
  submitted_at: string | null
  sla_due_on: string | null
  /** The legal clock (Rule 4(3)): set once the registration fee is paid. */
  legal_due_on?: string | null
  created_at: string
  updated_at: string
}

export interface ApplicationDocument {
  id: string
  doc_type: string
  subtype: string
  file: string | null
  original_name: string
  reference: string
  status: string
  remarks: string
  created_at: string
}

/** The wizard state as the server returns it: the encrypted NID blobs are never included. */
export type FormData = Record<string, any> // eslint-disable-line @typescript-eslint/no-explicit-any -- free-form step data (documented in docs/API.md)

/** Where the vehicle's chassis data came from and what the approver still has to decide (R3.2). */
export interface ChassisReview {
  source: 'MASTER' | 'MANUAL'
  in_master: boolean
  chassis_master_id: string | null
  not_in_master: boolean
  chassis_no: string
  motor_no: string
  manufacturer_name_text: string
  model_name: string
  body_colour: string
  manufacture_year: number | null
  passenger_capacity: number
  edits: { field: string; master: unknown; value: unknown }[]
  decision: '' | 'ADD_TO_MASTER' | 'KEEP_MANUAL'
  decision_reason: string
  needs_decision: boolean
  manufacturers: { id: string; name_bn: string; name_en: string }[]
}

export interface ServiceRequestRow {
  key: string
  before: string
  after: string
}

export interface ApplicationDetail extends ApplicationRow {
  /** The vehicle's current garage (staff only). */
  garage?: {
    id: string
    garage_no: string
    name_bn: string
    name_en: string
    status: 'PENDING' | 'APPROVED' | 'SUSPENDED' | 'CLOSED'
  } | null
  /** This officer may correct the registration area now (an open task of the application). */
  can_correct_area?: boolean
  /** Set for service and transfer requests: what is asked to change. */
  service_request?: { rows: ServiceRequestRow[] } | null
  chassis_review?: ChassisReview | null
  nid_check?: {
    result: 'VERIFIED' | 'PARTIAL' | 'NOT_FOUND' | 'BLOCKED'
    mismatched: { field: string }[]
    checked_at: string
    checked_by_name?: string
  } | null
  /** what the officer has already recorded for the applicant (staff only) */
  applicant_verified?: { nid: boolean; link: boolean } | null
  form_data: FormData
  documents: ApplicationDocument[]
  vehicle_id: string | null
  registration_id?: string | null
  appeal_deadline?: string | null
  /** the one appeal an application can have */
  appeal?: {
    id: string
    appeal_no: string
    filed_on: string
    decision: '' | 'UPHELD' | 'OVERTURNED'
    decided_at: string | null
  } | null
  rejection_letter_issued_at?: string | null
  applicant_person_id: string | null
  assisted_by_name: string
  can_edit: boolean
}

/** How the form fee was settled (W5.2). `legacy`: a paper form sold before the system. */
export interface FormPurchase {
  source: 'ONLINE' | 'COUNTER' | 'PAY_ORDER' | 'LEGACY'
  amount: string
  bought_at: string
  valid_until: string | null
  invoice_id: string | null
  payment_no: string | null
  receipt_id: string | null
  receipt_no: string | null
  legacy: boolean
}

export interface BasicDetails {
  name_bn: string
  name_en: string
  mobile: string
  email: string
}

export interface Draft extends ApplicationDetail {
  steps: Record<StepName, StepInfo>
  valid: boolean
  basic: Partial<BasicDetails>
  form_purchase: FormPurchase | null
}

export interface OutsideSystemRow {
  application_id: string
  application_no: string
  state: string
  type: string
  buyer_name_bn: string
  buyer_name_en: string
  buyer_mobile: string
  remark: string
  marked_at: string
  marked_by: string
}

export interface StepSaveResponse {
  step: StepName
  data: FormData
  valid: boolean
  errors: Issue[]
  warnings: Warning[]
  flags: FlagCode[]
  draft: Draft
}

export interface TimelineEvent {
  id: string
  event: string
  actor_type: string
  actor_name: string
  data: Record<string, unknown>
  at: string
}

export interface WizardZone {
  id: string
  code: string
  area_code_bn: string
  area_code_en: string
  name_bn: string
  name_en: string
  colour_hex: string
  colour_name_bn: string
  colour_name_en: string
  quota: number | null
  used: number
  is_sample: boolean
}

export interface WizardGarage {
  id: string
  garage_no: string
  name_bn: string
  name_en: string
  ward_number: number
  op_zone_code: string
  colour_hex: string
  lon: number
  lat: number
  has_charging: boolean
  is_sample?: boolean
  /** Officers see the status (only APPROVED garages are listed; X2.2). */
  status?: string
  capacity: number
  /** Places left; `null` when the garage has no limit. */
  free_places: number | null
  /** The garage licence's number and last day (X7.3). */
  licence_no?: string
  licence_valid_to?: string | null
}

export interface WizardVehicle {
  id: string
  chassis_no: string
  motor_no: string
  status: string
  capacity: number
  owner_name_bn: string
  owner_name_en: string
  owner_nid: string
}

export interface RequiredDoc {
  key: string
  count: number
  required: boolean
  needsFile: boolean
}

/** Mirrors `workflow/required_documents.py`: the extra paper of a vehicle already on the road. */
export const REGULARISE_DOCS: RequiredDoc[] = [
  { key: 'vehicle_proof', count: 1, required: true, needsFile: true },
]

/** Mirrors `workflow/required_documents.py` for NEW and REGULARISE. */
export const REQUIRED_DOCS: RequiredDoc[] = [
  { key: 'nid_copy', count: 1, required: true, needsFile: true },
  { key: 'photo', count: 2, required: true, needsFile: true },
  { key: 'signature', count: 1, required: true, needsFile: true },
  // the sale of the form recorded its receipt already (W5.2), so the paper may be left out
  { key: 'fee_receipt', count: 1, required: false, needsFile: false },
  { key: 'signed_form', count: 1, required: true, needsFile: true },
  { key: 'fitness_cert', count: 1, required: false, needsFile: true },
  { key: 'buet_clearance', count: 1, required: false, needsFile: true },
  { key: 'insurance', count: 1, required: false, needsFile: true },
]
