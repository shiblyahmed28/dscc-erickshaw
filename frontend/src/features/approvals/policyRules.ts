import type { PolicyStep } from './types'

/** A step that is not an officer task needs no role: a payment, booking or system stage, or a step
 * of the applicant (the stages of W5.1). Only officer tasks pick a role. */
export function needsNoRole(step: PolicyStep): boolean {
  const staged = step as PolicyStep & { stage_kind?: string; organisation_kind?: string }
  return (
    (staged.stage_kind ?? 'TASK') !== 'TASK' ||
    ['CITIZEN', 'SYSTEM'].includes(staged.organisation_kind ?? '')
  )
}
