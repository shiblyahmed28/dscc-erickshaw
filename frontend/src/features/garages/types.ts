export type PlaceKind = 'garage' | 'charging_point' | 'parking_area'
export type PlaceStatus = 'PENDING' | 'APPROVED' | 'SUSPENDED' | 'CLOSED'

export interface Place {
  id: string
  name_bn: string
  name_en: string
  ward: string
  ward_number: number
  op_zone_code: string
  colour_hex: string
  lon: number
  lat: number
  capacity: number
  status: PlaceStatus
  is_sample: boolean
  is_active: boolean
  // garage
  garage_no?: string
  owner_person?: string | null
  owner_name?: string
  address_bn?: string
  address_en?: string
  area?: string | null
  area_other_text?: string
  address_line?: string
  has_charging?: boolean
  uses_solar?: boolean
  charging_licence_no?: string
  charging_licence_valid_to?: string | null
  /** The garage licence's status (X7.3): ACTIVE, EXPIRED, SUSPENDED, CANCELLED, CLOSED or NONE. */
  licence_status?: string
  // charging point / parking area
  licence_no?: string
  licence_valid_to?: string | null
  operator_name?: string
}

export interface PlaceBody {
  name_bn: string
  name_en: string
  lon: number
  lat: number
  ward?: string | null
  ward_override_reason?: string
  capacity?: number
  owner_person?: string | null
  address_bn?: string
  address_en?: string
  area?: string | null
  area_other_text?: string
  address_line?: string
  has_charging?: boolean
  uses_solar?: boolean
  charging_licence_no?: string
  charging_licence_valid_to?: string | null
  licence_no?: string
  licence_valid_to?: string | null
  operator_name?: string
}

export const KIND_PATH: Record<PlaceKind, string> = {
  garage: 'garages',
  charging_point: 'charging-points',
  parking_area: 'parking-areas',
}
export const KIND_ROUTE: Record<PlaceKind, string> = KIND_PATH
