import type { components } from '@/shared/api/schema'
import type { FeeSummary } from '@/features/finance/components/FeeBreakdown'
import type { CitizenRegistration } from '@/features/registration/types'
import type { Draft, FormData, Issue, Warning, WizardGarage } from '@/features/applications/types'

export interface CitizenProfile {
  person_id: string
  name_bn: string
  name_en: string
  father_name: string
  mother_name: string
  date_of_birth: string
  gender: string
  mobile: string
  email: string
  occupation: string
  education: string
  education_other?: string
  marital_status: string
  present_address: string
  permanent_address: string
  present_area: string | null
  present_area_other_text: string
  present_ward: string | null
  present_ward_overridden: boolean
  present_address_line: string
  permanent_area: string | null
  permanent_area_other_text: string
  permanent_ward: string | null
  permanent_address_line: string
  permanent_is_outside_dscc: boolean
  permanent_outside_text: string
  nid: string
  nid_verify_status: string
}

export interface CitizenMe {
  id: string
  email: string
  full_name_bn: string
  full_name_en: string
  profile_complete: boolean
  link_verified: boolean
  identity_locked: boolean
  profile: CitizenProfile | null
}

export interface FormFee {
  status: 'DUE' | 'PAID'
  amount: string | null
  ref: string | null
  /** The invoice to pay on the payment page (W5.2). */
  invoice_id?: string
  invoice_no?: string
  /** Base, VAT, Tax and the total payable (R4.1). */
  breakdown?: FeeSummary | null
}

/** A citizen's application. The wizard step components were written for the counter's `Draft`, so
 * this keeps its shape (officer-only fields such as `flags` are simply absent at run time). */
export interface OpenClarification {
  id: string
  question: string
  asked_at: string
}

export type CitizenApplication = Omit<Draft, 'flags' | 'channel'> & {
  form_fee: FormFee | null
  can_withdraw: boolean
  open_clarifications: OpenClarification[]
  return_reason: string
  can_resubmit: boolean
  /** W6 audit: the countersigned Form-4 can be downloaded (DSCC setting on, certificate valid) */
  form4_available?: boolean
}

/** X9.4: the one "what happens next" answer (``citizen.next_actions.next_action``). */
export type NextStep = components['schemas']['NextStep']

export interface CitizenApplicationRow {
  next_step: NextStep
  id: string
  application_no: string
  type: 'NEW' | 'REGULARISE'
  state: Draft['state']
  op_zone_code: string | null
  colour_hex: string | null
  chassis_no: string
  submitted_at: string | null
  sla_due_on: string | null
  created_at: string
  updated_at: string
}

export interface CitizenStepResponse {
  step: string
  valid: boolean
  errors: Issue[]
  warnings: Warning[]
  application: CitizenApplication
}

export interface CitizenTimelineEntry {
  at: string
  event: string
  title_bn: string
  title_en: string
  by: 'you' | 'office' | 'system'
  sla_due_on?: string
}

export interface CitizenVehicle {
  id: string
  chassis_no: string
  motor_no: string
  model_name: string
  passenger_capacity: number
  status: string
  op_zone_code: string | null
  colour_hex: string | null
  registration: CitizenRegistration | null
}

export type { FormData, WizardGarage }

/** The online wizard's steps in order (the owner step is the citizen themself, done at creation). */
export const CITIZEN_STEPS = [
  'vehicle',
  'zone_garage',
  'drivers',
  'documents',
  'declaration',
] as const
export type CitizenStep = (typeof CITIZEN_STEPS)[number]
