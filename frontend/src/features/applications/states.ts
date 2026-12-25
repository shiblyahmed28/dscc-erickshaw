import type { ChipVariant } from '@/shared/components/StatusChip'
import type { ApplicationRow } from './types'

/** The lifecycle of REVISION_W §2 (W5.1); the words are in `applications:state.*`. */
export const APPLICATION_STATES = [
  'DRAFT',
  'FORM_BOUGHT',
  'FITNESS_FEE_DUE',
  'FITNESS_FEE_PAID',
  'INSPECTION_SCHEDULED',
  'FITNESS_FAILED',
  'AWAITING_COUNTERSIGN',
  'FITNESS_COMPLETED',
  'REGISTRATION_FEE_DUE',
  'REGISTRATION_FEE_PAID',
  'UNDER_DSCC_VERIFICATION',
  'RETURNED',
  'AWAITING_FINAL_APPROVAL',
  'REJECTED',
  'APPEALED',
  'REGISTERED',
  'READY_FOR_COLLECTION',
  'COLLECTED',
  'CANCELLED',
  'WITHDRAWN',
] as const

export type ApplicationState = (typeof APPLICATION_STATES)[number]

/** Colour of the status chip (the word is always shown too). */
export const STATE_VARIANT: Record<ApplicationState, ChipVariant> = {
  DRAFT: 'neutral',
  FORM_BOUGHT: 'neutral',
  FITNESS_FEE_DUE: 'warning',
  FITNESS_FEE_PAID: 'neutral',
  INSPECTION_SCHEDULED: 'neutral',
  FITNESS_FAILED: 'critical',
  AWAITING_COUNTERSIGN: 'neutral',
  FITNESS_COMPLETED: 'good',
  REGISTRATION_FEE_DUE: 'warning',
  REGISTRATION_FEE_PAID: 'neutral',
  UNDER_DSCC_VERIFICATION: 'neutral',
  RETURNED: 'warning',
  AWAITING_FINAL_APPROVAL: 'warning',
  REJECTED: 'critical',
  APPEALED: 'warning',
  REGISTERED: 'good',
  READY_FOR_COLLECTION: 'good',
  COLLECTED: 'good',
  CANCELLED: 'neutral',
  WITHDRAWN: 'neutral',
}

/** Registered, and the registration issued (plate, card, Blue Book exist). */
export const ISSUED_STATES: readonly string[] = ['READY_FOR_COLLECTION', 'COLLECTED']
const DECIDED_STATES: readonly string[] = [
  ...ISSUED_STATES,
  'REGISTERED',
  'REJECTED',
  'CANCELLED',
  'WITHDRAWN',
]
/** On the way between submit and the decision (an officer can still act). */
export const IN_PROGRESS_STATES: readonly string[] = [
  'FORM_BOUGHT',
  'FITNESS_FEE_DUE',
  'FITNESS_FEE_PAID',
  'INSPECTION_SCHEDULED',
  'AWAITING_COUNTERSIGN',
  'FITNESS_COMPLETED',
  'REGISTRATION_FEE_DUE',
  'REGISTRATION_FEE_PAID',
  'UNDER_DSCC_VERIFICATION',
  'AWAITING_FINAL_APPROVAL',
]

/** The translation key (namespace ``applications``) of an application's state. A service request
 * waiting for its fee is DRAFT in the records, but it is not a draft to the people who read it. */
export function stateLabelKey(a: { state: string; submitted_at?: string | null }): string {
  return a.state === 'DRAFT' && a.submitted_at ? 'requested.feeDue' : `state.${a.state}`
}

/** Only an application for a registration has a Form-1; a service or a transfer does not. */
export const hasForm1 = (type: string): boolean => type === 'NEW' || type === 'REGULARISE'

/** The day a decision is due: the legal clock's once it runs, before that the estimate made at the
 * submit (the reports do the same; X11, I-50). None once it is decided: no date is waited for. */
export const dueOn = (
  a: Pick<ApplicationRow, 'sla_due_on' | 'legal_due_on'> & { state?: string },
): string | null =>
  a.state && DECIDED_STATES.includes(a.state) ? null : (a.legal_due_on ?? a.sla_due_on)
