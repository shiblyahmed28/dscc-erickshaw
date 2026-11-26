import type { Draft, StepInfo, StepName } from './types'
import { STEP_ORDER } from './types'

const info = (valid: boolean, saved = valid, over: Partial<StepInfo> = {}): StepInfo => ({
  saved,
  valid,
  errors: [],
  warnings: [],
  ...over,
})

/** A draft for tests: ``valid`` lists the steps that are complete. */
export function makeDraft(valid: StepName[] = [], over: Partial<Draft> = {}): Draft {
  const steps = Object.fromEntries(
    STEP_ORDER.map((s) => [s, info(valid.includes(s))]),
  ) as Draft['steps']
  return {
    id: 'd1',
    application_no: 'APP-2026-000007',
    type: 'NEW',
    channel: 'COUNTER',
    state: 'FORM_BOUGHT',
    flags: [],
    op_zone: null,
    op_zone_code: null,
    colour_hex: null,
    registration_area: null,
    registration_area_name_en: '',
    registration_area_name_bn: '',
    registration_ward: null,
    registration_ward_number: null,
    registration_ward_overridden: false,
    owner_name_bn: '',
    owner_name_en: '',
    chassis_no: '',
    submitted_at: null,
    sla_due_on: null,
    created_at: '2026-11-20T10:00:00Z',
    updated_at: '2026-11-20T10:00:00Z',
    form_data: {},
    documents: [],
    vehicle_id: null,
    applicant_person_id: null,
    assisted_by_name: '',
    can_edit: true,
    steps,
    valid: valid.length === STEP_ORDER.length,
    basic: {},
    form_purchase: null,
    ...over,
  }
}

export const FULL_FORM = {
  owner: {
    mode: 'new',
    person: { name_bn: 'রহিম', nid_last4: '4567' },
    summary: { name_bn: 'রহিম উদ্দিন', name_en: 'RAHIM UDDIN', nid_masked: '•••••• 4567', age: 37 },
  },
  vehicle: {
    mode: 'new',
    summary: { chassis_no: 'WCH000001', motor_no: 'WMT000001', capacity: 4 },
  },
  zone_garage: {
    op_zone_id: 'z3',
    zone_summary: { code: 'Z3', name_bn: 'অঞ্চল গ', name_en: 'Zone GA' },
    garage: { mode: 'new', summary: { name_bn: 'আমার গ্যারেজ', name_en: 'My Garage' } },
    owner_is_garage_owner: true,
  },
  drivers: {
    drivers: [
      {
        shift: 'DAY',
        who: 'new',
        summary: { name_bn: 'চালক এক', name_en: 'DRIVER ONE', nid_masked: '•••••• 1111', age: 30 },
      },
      { shift: 'NIGHT', who: 'owner' },
    ],
  },
  documents: {
    receipt_no: 'R-1001',
    items: [
      { key: 'nid_copy', file_id: 'f1' },
      { key: 'photo', file_id: 'f2' },
      { key: 'photo', file_id: 'f3' },
      { key: 'signed_form', file_id: 'f4' },
    ],
  },
  declaration: { signed: true },
}
