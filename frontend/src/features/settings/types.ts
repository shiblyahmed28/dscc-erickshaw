export type VersionStatus = 'CURRENT' | 'FUTURE' | 'PAST'

export interface PlanAdjust {
  id: string
  effective_from: string
  old_effective_to: string | null
  new_effective_to: string | null
}

/** What a change would do (the server's dry-run answer). */
export interface Plan {
  kind: 'change' | 'edit' | 'delete'
  effective_from: string | null
  effective_to: string | null
  adjusts: PlanAdjust[]
  deletes: string | null
  back_dated: boolean
  open_deadlines: unknown[]
}

export interface JsonSchema {
  type?: string
  enum?: unknown[]
  minimum?: number
  items?: JsonSchema
  properties?: Record<string, JsonSchema>
  required?: string[]
}

export interface RuleVersion {
  id: string
  code: string
  value: unknown
  description_bn: string
  description_en: string
  gazette_ref: string
  effective_from: string
  effective_to: string | null
  status: VersionStatus
  editable: boolean
}

export interface RuleRow {
  code: string
  description_bn: string
  description_en: string
  schema: JsonSchema
  current: RuleVersion | null
  next: RuleVersion | null
  version_count: number
}

export interface FeeVersion {
  id: string
  code: string
  name_bn: string
  name_en: string
  amount: string
  passenger_capacity: number | null
  gazette_ref: string
  is_active: boolean
  vat_applicable: boolean
  tax_applicable: boolean
  note_bn: string
  note_en: string
  effective_from: string
  effective_to: string | null
  status: VersionStatus
  editable: boolean
}

export interface FeeRow {
  code: string
  name_bn: string
  name_en: string
  passenger_capacity: number | null
  pending: boolean
  current: FeeVersion | null
  next: FeeVersion | null
  version_count: number
}

export interface CalendarException {
  date: string
  is_working_day: boolean
  note_bn: string
  note_en: string
  past: boolean
}

export interface CalendarYear {
  year: number
  today: string
  weekend_days: number[]
  exceptions: CalendarException[]
}

export interface ImportLine {
  line: number
  date: string
  is_working_day: boolean | null
  note_bn: string
  note_en: string
  status: 'ok' | 'error'
  action: '' | 'create' | 'update' | 'remove' | 'unchanged'
  errors: string[]
}

export interface ImportReport {
  rows: ImportLine[]
  errors: number
  counts: { create: number; update: number; remove: number; unchanged: number }
  committed: boolean
}

export interface ChangeInput {
  effective_from: string
  gazette_ref: string
  reason: string
}

export interface TaxVersion {
  id: string
  vat_rate: string
  vat_label_bn: string
  vat_label_en: string
  tax_mode: 'PERCENT' | 'FIXED'
  tax_value: string
  tax_label_bn: string
  tax_label_en: string
  show_tax_when_zero: boolean
  gazette_ref: string
  effective_from: string
  effective_to: string | null
  status: VersionStatus
  editable: boolean
}

export interface TaxOverview {
  current: TaxVersion | null
  versions: TaxVersion[]
}

export interface TaxPreview {
  base: string
  vat: string
  tax: string
  total: string
}
