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
}

export interface Target {
  slot?: string | null
  place?: string | null
  date?: string | null
  start_time?: string | null
  end_time?: string | null
}
