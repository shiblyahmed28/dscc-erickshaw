export type Period = 'today' | '7d' | '30d' | 'month' | 'fy' | 'custom'

export interface DashboardFilters {
  zones: string[]
  wards: string[]
  capacity: '' | '2' | '4'
  period: Period
  from: string
  to: string
}

export const DEFAULT_FILTERS: DashboardFilters = {
  zones: [],
  wards: [],
  capacity: '',
  period: 'today',
  from: '',
  to: '',
}

export interface RevenueSummary {
  total: string
  by_channel: Record<string, string>
  by_fee: Record<string, string>
  by_zone: Record<string, string>
  source: { bn: string; en: string }
  gross?: string
  refunded?: string
}

export interface Kpis {
  asof: string
  filters: { period: string; from: string; to: string }
  windows: { observed_hours: number; active_days: number }
  registered: number
  eligible: number
  not_eligible: number
  overdue: number
  fitness_expired: number
  suspended: number
  /** Registrations with a case filed in the period (Q10). */
  penalised: number
  owners_over_limit: number
  arrears: string
  observed: number
  active: number
  tracked: number | null
  out_of_zone: number
  applications: {
    submitted: number
    approved: number
    rejected: number
    in_review: number
    sla_breached: number
  }
  revenue: RevenueSummary | null
}

export interface ZoneSummary {
  op_zone_id: string
  code: string
  colour_hex: string
  name_bn: string
  name_en: string
  registered: number
  eligible: number
  observed: number
  active: number
  quota: number | null
  label_point: { lat: number; lon: number } | null
}

export interface MapSummary {
  asof: string
  zones: ZoneSummary[]
}

export interface TrendPoint {
  bucket: string
  value: number | string
}
export interface Trend {
  metric: string
  group: string
  points: TrendPoint[]
}

export interface TransitStep {
  step_no: number
  name_bn: string
  name_en: string
  /** Open tasks waiting at this step. */
  count: number
  /** Mean days those tasks have waited. */
  avg_wait_days: number
  /** The step with the most waiting tasks (only when there is any). */
  busiest: boolean
}

export interface Pipeline {
  stages: { stage: string; count: number }[]
  /** Services with an active policy and their open tasks; the one the steps belong to. */
  services?: { code: string; open: number }[]
  service?: string
  steps?: TransitStep[]
}

export interface ActivityItem {
  id: number
  at: string
  code: string
  severity: 'alert' | 'info'
  title_bn: string
  title_en: string
  link: string
}
export interface Activity {
  results: ActivityItem[]
  next: number | null
  asof: string
}

export interface Paged<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type DrilldownKpi =
  | 'registered'
  | 'eligible'
  | 'not_eligible'
  | 'observed'
  | 'overdue'
  | 'fitness_expired'
  | 'suspended'
  | 'owners_over_limit'
  | 'out_of_zone'
  | 'in_review'
  | 'sla_breached'
  | 'revenue'

/** Rows of the drill-down families; fields not used by a family are absent. */
export type DrillRow = Record<string, string | number | boolean | null | string[] | undefined>

export interface ZonePage {
  zone: {
    id: string
    code: string
    name_bn: string
    name_en: string
    colour_hex: string
    quota: number | null
  }
  kpis: Kpis
  wards: {
    ward_id: string
    number: number
    name_bn: string
    name_en: string
    registered: number
    eligible: number
    observed: number
    garages: number
  }[]
  top_garages: {
    garage_id: string
    garage_no: string
    name_bn: string
    name_en: string
    ward_number: number
    vehicles: number
  }[]
}
