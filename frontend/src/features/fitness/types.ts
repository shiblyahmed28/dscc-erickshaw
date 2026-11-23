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
  has_defect_notice: boolean
  certificate: Certificate | null
  items: InspectionItem[]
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
