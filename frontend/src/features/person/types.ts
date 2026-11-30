export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface PersonRow {
  id: string
  name_bn: string
  name_en: string
  nid_masked: string
  /** False for a person registered without a NID (nid_masked is then empty). */
  has_nid: boolean
  /** Already masked by the API unless the viewer holds `person.view_mobile`. */
  mobile: string
  owner_no: string | null
  driver_no: string | null
  is_owner: boolean
  is_driver: boolean
  present_ward: string | null
  present_ward_number: number | null
  nid_verify_status: NidVerifyStatus
}

export type NidVerifyStatus = 'UNVERIFIED' | 'MANUAL_VERIFIED' | 'API_VERIFIED' | 'FAILED'

export interface DriverRow extends PersonRow {
  blood_group: string
  training_status: string
  brta_licence_expiry: string | null
  card_status: string
}

export interface OwnerProfile {
  owner_no: string
  declared_regs_other_cc: number
  over_limit_flag: boolean
}

export interface DriverProfile {
  driver_no: string
  blood_group: string
  brta_licence_no: string
  brta_licence_expiry: string | null
  training_status: string
  card_no: string | null
  card_status: string
}

export interface PersonDetail extends PersonRow {
  father_name: string
  mother_name: string
  spouse_name: string
  date_of_birth: string
  gender: string
  email: string
  occupation: string
  education: string
  education_other?: string
  marital_status: string
  dependants_count: number | null
  present_address: string
  permanent_address: string
  present_area: string | null
  present_area_other_text: string
  present_ward_overridden: boolean
  present_op_zone: string | null
  present_address_line: string
  permanent_area: string | null
  permanent_area_other_text: string
  permanent_ward: string | null
  permanent_ward_overridden: boolean
  permanent_address_line: string
  permanent_is_outside_dscc: boolean
  permanent_outside_text: string
  photo_file: string | null
  nid_verified_at: string | null
  owner_profile: OwnerProfile | null
  driver_profile: DriverProfile | null
  nid_verify_mode: 'off' | 'manual' | 'api'
}

export interface PersonDocument {
  id: string
  doc_type: string
  file: string
  original_name: string
  status: 'PENDING' | 'VERIFIED' | 'REJECTED'
  verified_at: string | null
  remarks: string
  created_at: string
}

export interface TrainingRecord {
  id: string
  provider: string
  course: string
  completed_on: string
  certificate_no: string
  file: string | null
}

/** Body of create / update (Schedule I). `nid` is only sent on create or an audited NID change. */
export interface PersonBody {
  name_bn: string
  name_en: string
  father_name: string
  mother_name: string
  spouse_name: string
  date_of_birth: string
  gender: string
  mobile: string
  email: string
  occupation: string
  education: string
  education_other?: string
  marital_status: string
  dependants_count: number | null
  present_address: string
  permanent_address: string
  present_ward: string | null
  // R1.3 structured addresses (blocks are written with ``writeAddress``)
  present_area?: string | null
  present_area_other_text?: string
  present_address_line?: string
  permanent_area?: string | null
  permanent_area_other_text?: string
  permanent_ward?: string | null
  permanent_address_line?: string
  permanent_is_outside_dscc?: boolean
  permanent_outside_text?: string
}

export type DocumentType = 'NID_COPY' | 'PHOTO' | 'TRAINING_CERT' | 'MEDICAL' | 'OTHER'

/** The gender master list (backend `person.enums.Gender`); labels in the `person` namespace. */
export const GENDERS = ['MALE', 'FEMALE', 'THIRD_GENDER'] as const
