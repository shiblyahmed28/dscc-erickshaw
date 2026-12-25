export type RegistrationStatus = 'ACTIVE' | 'SUSPENDED' | 'CANCELLED' | 'EXPIRED'
export type StatusWord = 'VALID' | 'NOT_ELIGIBLE' | 'SUSPENDED' | 'CANCELLED'

export interface Registration {
  id: string
  registration_no: string
  vehicle_id: string
  chassis_no: string
  application_id: string | null
  plate_no_bn: string
  plate_no_en: string
  area_code_bn: string
  area_code_en: string
  plate_serial: number
  first_registered_on: string
  valid_from: string
  valid_until: string
  economic_life_end: string
  status: RegistrationStatus
  status_reason: string
  zone: { code: string; name_bn: string; name_en: string; colour_hex: string }
  owner_name: { bn: string; en: string }
  eligible: boolean
  status_word: StatusWord
  reasons: string[]
  documents: { plate: boolean; card: boolean; blue_book: boolean }
  qr_svg: string
  created_at: string
  /** Plate numbers carried before (a ward change re-formats the number). */
  previous_numbers?: { plate_no_bn: string; plate_no_en: string; until: string }[]
}

export interface Paged<T> {
  count: number
  results: T[]
}

/** What a citizen sees for their own vehicle. */
export interface CitizenRegistration {
  registration_no: string
  plate_no_bn: string
  plate_no_en: string
  area_code_bn: string
  area_code_en: string
  plate_serial: number
  status: RegistrationStatus
  status_word: StatusWord
  valid_until: string
  qr_svg: string
  has_blue_book: boolean
  has_plate: boolean
  has_card: boolean
  /** An ownership transfer the owner sent and that is not decided yet (the buyer pays for it). */
  transfer_request?: { application_no: string; submitted_at: string } | null
  /** W6.3: the fitness certificate of this vehicle and its open renewal, if any. */
  fitness?: CitizenFitness
}

export interface CitizenFitness {
  state: 'VALID' | 'EXPIRING' | 'EXPIRED' | 'NONE'
  valid_until: string | null
  days_left: number | null
  legal_to_operate: boolean
  renewal_application_id: string | null
  renewal_application_no: string | null
}
