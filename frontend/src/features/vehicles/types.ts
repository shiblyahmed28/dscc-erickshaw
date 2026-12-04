export type VehicleStatus = 'DRAFT' | 'REGISTERED' | 'SUSPENDED' | 'CANCELLED' | 'END_OF_LIFE'
export type Shift = 'DAY' | 'NIGHT' | 'FULL'
export type PhotoView = 'FRONT' | 'BACK' | 'LEFT' | 'RIGHT' | 'CHASSIS_NO' | 'MOTOR_NO'
export const PHOTO_VIEWS: PhotoView[] = ['FRONT', 'BACK', 'LEFT', 'RIGHT', 'CHASSIS_NO', 'MOTOR_NO']

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface VehicleRow {
  id: string
  chassis_no: string
  motor_no: string
  model: string | null
  model_name: string
  manufacturer_name_text: string
  passenger_capacity: 2 | 4
  status: VehicleStatus
  op_zone: string | null
  op_zone_code: string | null
  colour_hex: string | null
  owner_name_bn: string
  owner_name_en: string
  /** X7.2: the garage this vehicle is linked to has a licence that has ended. */
  garage_licence_expired: boolean
  garage_licence_valid_to: string | null
  created_at: string
}

export interface VehicleOwner {
  person_id: string
  name_bn: string
  name_en: string
  nid: string
  owner_no: string | null
  since: string
}

export interface VehicleDriver {
  id: string
  shift: Shift
  person_id: string
  name_bn: string
  name_en: string
  driver_no: string | null
  since: string
}

export interface VehicleGarageLink {
  id: string
  garage_id: string
  garage_no: string
  name_bn: string
  name_en: string
  ward_number: number
  owner_is_vehicle_owner: boolean
  since: string
}

export interface VehiclePhoto {
  id: string
  view: PhotoView
  file: string
  taken_at: string
  is_current: boolean
}

export interface VehicleDetail extends VehicleRow {
  chassis_no_raw: string
  motor_no_raw: string
  controller_no: string
  body_colour: string
  manufacture_year: number | null
  insurance_policy_no: string
  battery_type: string
  battery_count: number | null
  owner: VehicleOwner | null
  garage: VehicleGarageLink | null
  drivers: VehicleDriver[]
  photos: VehiclePhoto[]
}

export interface Duplicate {
  field: 'chassis' | 'motor'
  vehicle_id: string
  status: VehicleStatus
  owner_name_bn: string
  owner_name_en: string
  owner_nid: string
}

export interface Manufacturer {
  id: string
  code: string
  name_bn: string
  name_en: string
  phone: string
  email: string
  contact_person: string
  licence_no: string
  licence_valid_to: string | null
  address: string
  status: 'ACTIVE' | 'SUSPENDED'
  is_active: boolean
  is_sample: boolean
  seats: number[]
  licence_valid: boolean
  organisation_code: string | null
}

export interface ApprovedModel {
  id: string
  manufacturer: string
  manufacturer_name_bn: string
  manufacturer_name_en: string
  model_name: string
  passenger_capacity: 2 | 4
  buet_ref: string
  approved_on: string | null
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'WITHDRAWN'
  is_sample: boolean
}

export interface VehicleBody {
  chassis_no: string
  motor_no: string
  model: string | null
  passenger_capacity: number | null
  op_zone: string | null
  controller_no: string
  manufacturer_name_text: string
  body_colour: string
  manufacture_year: number | null
  insurance_policy_no: string
  battery_type: string
  battery_count: number | null
}
