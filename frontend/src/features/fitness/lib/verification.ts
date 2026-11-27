import type { Inspection, VerificationKey } from '../types'

export const VERIFICATION_KEYS: VerificationKey[] = ['documents', 'nid', 'chassis']

/** True when the inspection belongs to an application: a pass then needs the three ticks. */
export function needsVerification(data: Inspection): boolean {
  return data.application_id !== null
}

export function verificationDone(data: Inspection): boolean {
  return VERIFICATION_KEYS.every((k) => data.verification?.[k] === true)
}
