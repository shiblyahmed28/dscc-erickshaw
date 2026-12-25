export type InspectionKind = 'INITIAL' | 'ANNUAL' | 'REINSPECTION' | 'DEFECT_CHECK'
export type InspectionResultCode = 'PASS' | 'FAIL' | ''
export type CertStatus = 'PENDING_COUNTERSIGN' | 'VALID' | 'EXPIRED' | 'REVOKED'

export interface BilingualName {
  bn: string
  en: string
}

export interface Certificate {
  id: string
  cert_no: string
  status: CertStatus
  vehicle_id: string
  chassis_no: string
  inspection_id: string
  inspection_no: string
  application_id: string | null
  issued_on: string | null
  valid_until: string | null
  countersigned_at: string | null
  countersigned_by_name: BilingualName | null
  countersigned_by_designation: BilingualName | null
  inspector_name: BilingualName
  inspector_designation: BilingualName
  inspected_at: string
  refusal_reason: string
  revoke_reason: string
  fee_status: string
  created_at: string
}

export interface ChecklistItem {
  code: string
  name_bn: string
  name_en: string
  criteria_bn: string
  criteria_en: string
  is_mandatory: boolean
  sort_order: number
  measure_unit: string
  limit_rule: string
  /** The limit in force today (the stored limit is fixed when the inspection is completed). */
  limit: number | null
}

export interface InspectionItem extends ChecklistItem {
  passed: boolean | null
  measured_value: number | null
  limit_value: number | null
  remarks: string
  photo_file_id: string | null
}

export interface SerialCheck {
  key: string
  label_bn: string
  label_en: string
  recorded: string
  matches: boolean | null
}

export interface ChipResultStored {
  outcome: 'PASS' | 'FAIL' | 'IDENTIFIED'
  reason: string
  uid: string
  checked_at: string
}

export interface Inspection {
  id: string
  inspection_no: string
  kind: InspectionKind
  vehicle_id: string
  chassis_no: string
  zone_code: string
  application_id: string | null
  checklist_version: string
  inspector_name: BilingualName
  inspector_designation: BilingualName
  inspected_at: string
  completed_at: string | null
  result: InspectionResultCode
  defects_summary: string
  needs_reinspection: boolean
  /** Why a re-inspection cannot be started now (Police settings, or a booking is needed). */
  reinspection_block?: { code: string; message_bn: string; message_en: string } | null
  has_defect_notice: boolean
  certificate: Certificate | null
  items: InspectionItem[]
  /** W6.2: the inspector's three ticks and free notes. */
  verification: Partial<Record<VerificationKey, boolean>>
  /** X5.4: the part numbers to match (the first inspection of a new vehicle). */
  serial_checks?: SerialCheck[]
  /** X13.2: a chassis with a chip needs its chip tapped; the server keeps the result. */
  chip_check?: { required: boolean; present?: boolean; result: ChipResultStored | null }
  notes: string
  fee: {
    invoice_id: string
    invoice_no: string
    status: 'UNPAID' | 'PARTIAL' | 'PAID' | 'CANCELLED' | 'REFUNDED'
    total: string
    blocks_completion: boolean
  } | null
}

/** What the task review screen knows about an application's fitness. */
export interface FitnessSummary {
  vehicle_id: string
  inspection: {
    id: string
    inspection_no: string
    kind: InspectionKind
    result: InspectionResultCode
    open: boolean
    needs_reinspection: boolean
    has_defect_notice: boolean
    defects_summary: string
    /** why a re-inspection would be refused now (Police settings), or null */
    reinspection_block?: { code: string; message_bn: string; message_en: string } | null
  } | null
  certificate: Certificate | null
  can_record: boolean
  can_countersign: boolean
}

export interface ResultInput {
  item: string
  passed: boolean | null
  measured_value: number | null
  remarks: string
  photo_file: string | null
}

export interface Paged<T> {
  count: number
  results: T[]
}

export interface CitizenInspection {
  inspection: null | {
    inspection_no: string
    kind: InspectionKind
    result: InspectionResultCode
    inspected_at: string
    has_defect_notice: boolean
    failed: Array<{
      name_bn: string
      name_en: string
      measured_value: string | null
      limit_value: string | null
      unit: string
    }>
    certificate: null | { cert_no: string; status: CertStatus; valid_until: string | null }
  }
}

export type VerificationKey = 'documents' | 'nid' | 'chassis'

/** What the inspector compares before and while inspecting (W6.2, `GET …/inspections/{id}/context/`). */
export interface InspectionContext {
  /** X5.4: the manufacturer's picture of the stamped chassis plate. */
  plate_photo?: string | null
  /** X16: the chassis was typed by the applicant, it is not in the master. */
  chassis_not_in_master?: boolean
  application: {
    id: string
    application_no: string
    state: string
    type: string
    applicant_name_bn: string
    applicant_name_en: string
    zone_bn: string
    zone_en: string
    division_bn: string
    division_en: string
  } | null
  comparison: {
    has_master: boolean
    manufacturer_name: string
    rows: {
      key: string
      label_bn: string
      label_en: string
      manufacturer: string
      applicant: string
      match: boolean | null
    }[]
    mismatches: string[]
  } | null
  documents: {
    id: string
    doc_type: string
    subtype: string
    status: string
    file_id: string | null
    mime_type: string
    name: string
  }[]
  nid: {
    has_nid: boolean
    nid: string
    verify_status: string
    check: { status: string; detail: Record<string, unknown> } | null
  } | null
  booking: {
    status: string
    scheduled_on: string | null
    start_time: string | null
    place_bn: string
    place_en: string
    division_bn: string
    division_en: string
  } | null
  violations: { available: boolean; items: VehicleRecord[] } | null
  verification: Record<VerificationKey, boolean>
  notes: string
}

/** A case or accident of the inspected vehicle (X4.2): no names. */
export interface VehicleRecord {
  kind: 'CASE' | 'ACCIDENT'
  number: string
  on: string
  title_bn: string
  title_en: string
  amount: string
  status: string
  unpaid: boolean
}

export interface Checklist {
  id: string
  version: string
  effective_from: string
  effective_to: string | null
  approved_ref: string
  items: ChecklistItem[]
}

export interface ChecklistInput {
  version: string
  effective_from: string
  approved_ref?: string
  items: {
    code: string
    name_bn: string
    name_en: string
    criteria_bn?: string
    criteria_en?: string
    is_mandatory: boolean
    measure_unit?: string
    limit_rule?: string
  }[]
}
