/** A minimal valid tracker answer for the screens that mount the citizen Tracker (X9.4) in tests
 * whose apiFetch mock otherwise answers every unknown path with the application itself. */
export const WAITING_TRACKER = {
  application_no: 'X',
  kind: 'NEW',
  root_application_no: null,
  state: 'SUBMITTED',
  label: { bn: 'জমা হয়েছে', en: 'Submitted' },
  next_action: { bn: '', en: '' },
  next_step: {
    code: 'WAIT_DSCC',
    title_bn: 'অপেক্ষা',
    title_en: 'Waiting',
    text_bn: 'অপেক্ষা করুন।',
    text_en: 'Please wait.',
    button: null,
    due_at: null,
    amount: null,
    appointment: null,
    blocking_party: 'DSCC',
  },
  waiting_for: { party: 'DSCC', since: null },
  steps: [],
  history: [],
  clock: { formally_received_on: null, legal_due_on: null, days_left: null, sla_days: 30 },
}
