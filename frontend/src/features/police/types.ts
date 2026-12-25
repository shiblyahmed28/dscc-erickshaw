export type BookingStatus = 'REQUESTED' | 'CONFIRMED' | 'CANCELLED' | 'NO_SHOW' | 'DONE'
export type BookingMode = 'SLOTS_OR_PROPOSE' | 'SLOTS_ONLY' | 'PROPOSE_ONLY'

export interface Paged<T> {
  count: number
  results: T[]
}

export interface Division {
  id: string
  code: string
  name_bn: string
  name_en: string
  sort_order: number
  is_active: boolean
  ward_count: number
  unreviewed_wards: number
}

export interface WardLine {
  ward_id: string
  ward_number: number
  ward_name_bn: string
  ward_name_en: string
  division: string | null
  needs_review: boolean
}

export interface Place {
  id: string
  division: string
  name_bn: string
  name_en: string
  address_bn: string
  address_en: string
  latitude: string | null
  longitude: string | null
  is_active: boolean
}

export interface Slot {
  id: string
  place: string
  place_name_bn: string
  place_name_en: string
  division: string
  date: string
  start_time: string
  end_time: string
  capacity: number
  is_open: boolean
  used: number
  free: number
}

export interface Booking {
  id: string
  application: string
  application_no: string
  application_state: string
  division: string
  division_name_bn: string
  division_name_en: string
  status: BookingStatus
  proposed_dates: string[]
  note: string
  slot: string | null
  place: string | null
  place_name_bn: string
  place_name_en: string
  scheduled_on: string | null
  start_time: string | null
  end_time: string | null
  assigned_to: string | null
  assigned_to_name: string
  assigned_to_name_bn?: string
  applicant_name_bn: string
  reschedule_count: number
  reason: string
  confirmed_at: string | null
  created_at: string
}

export interface CitizenBooking {
  mode: BookingMode
  division: { id: string; name_bn: string; name_en: string } | null
  can_book: boolean
  slots: Slot[]
  booking: Booking | null
  /** after a failed inspection: how many more are allowed (null while none has failed) */
  reinspection_left?: number | null
}

export interface Target {
  slot?: string | null
  place?: string | null
  date?: string | null
  start_time?: string | null
  end_time?: string | null
}

// ---- the dashboard and the fitness map (W6.3)
export type FitnessState = 'VALID' | 'EXPIRING' | 'EXPIRED' | 'NONE'
export const FITNESS_STATES: readonly FitnessState[] = ['VALID', 'EXPIRING', 'EXPIRED', 'NONE']
export type FitnessCounts = Record<FitnessState, number>

export interface DivisionRow {
  id: string
  code: string
  name_bn: string
  name_en: string
  waiting: number
  today: number
  pass: number
  fail: number
  queue: number
  fitness: FitnessCounts
}

export interface Dashboard {
  date: string
  scope: {
    all: boolean
    divisions: { id: string; code: string; name_bn: string; name_en: string }[]
  }
  bookings: {
    waiting: number
    unassigned: number
    today: number
    next_7_days: number
    no_show_30_days: number
  }
  inspections: {
    open: number
    today: number
    last_30_days: { pass: number; fail: number; pass_rate: number | null }
  }
  countersign_queue: { count: number; oldest_since: string | null }
  fitness: FitnessCounts & { window_days: number }
  renewals: { open: number }
  by_division: DivisionRow[]
  cases: {
    today: number
    this_month: number
    unpaid_fines: string
    top_offences: { offence_code: string; title_bn: string; title_en: string; count: number }[]
  }
  accidents: Record<'REPORTED' | 'UNDER_INVESTIGATION' | 'CLOSED' | 'FORWARDED', number>
  accidents_this_month: number
}

export interface FleetMap {
  date: string
  window_days: number
  divisions: {
    id: string
    code: string
    name_bn: string
    name_en: string
    boundary: GeoJSON.MultiPolygon | null
  }[]
  places: {
    id: string
    division: string
    name_bn: string
    name_en: string
    address_bn: string
    address_en: string
    lat: number
    lon: number
  }[]
  garages: {
    id: string
    name_bn: string
    name_en: string
    lat: number
    lon: number
    counts: FitnessCounts
    total: number
    worst: FitnessState
  }[]
}
