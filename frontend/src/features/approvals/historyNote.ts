import type { TFunction } from 'i18next'

/** The notes the system itself writes into a status history (backend `note=`), by their text. */
const SYSTEM_NOTES: Record<string, string> = {
  ONLINE: 'online',
  COUNTER: 'counter',
  PAY_ORDER: 'payOrder',
  LEGACY: 'legacy',
  'no application fee is due': 'noApplicationFee',
  'no fee is due': 'noFee',
  'retried after the paid fee': 'retried',
  'no policy': 'noPolicy',
  handover: 'handover',
  Issued: 'issued',
  'form expired': 'formExpired',
  'registration fee not paid by the deadline': 'feeDeadline',
  'registration fee payment reversed': 'regFeeReversed',
  'form fee payment reversed': 'formFeeReversed',
  'appeal upheld': 'appealUpheld',
  'appeal overturned': 'appealOverturned',
  DL_MAX_ATTEMPTS: 'maxAttempts',
}

/** A system note in the reader's language; what a person typed stays as they typed it. */
export function historyNote(note: string, t: TFunction<'approvals'>): string {
  const paid = /^paid (INV-\S+)$/.exec(note)
  if (paid) return t('history.note.paid', { invoice: paid[1] })
  const key = SYSTEM_NOTES[note]
  return key ? t(`history.note.${key}`) : note
}
