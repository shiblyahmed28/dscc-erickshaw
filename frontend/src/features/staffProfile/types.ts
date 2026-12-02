export interface Brief {
  id: string
  code: string
  name_bn: string
  name_en: string
}

export interface Posting {
  id: string
  office: Brief
  designation_bn: string
  designation_en: string
  from_date: string
  to_date: string | null
  order_no: string
}

export interface StaffProfile {
  id: string
  email: string
  phone: string
  full_name_bn: string
  full_name_en: string
  designation_bn: string
  designation_en: string
  posting_office: Brief | null
  employee_id: string
  joining_date: string | null
  blood_group: string
  emergency_contact_name: string
  emergency_contact_phone: string
  photo_file: string | null
  signature_file: string | null
  nid: string
  present_area: string | null
  present_area_name_bn: string
  present_area_name_en: string
  present_area_other_text: string
  present_ward: string | null
  present_ward_overridden: boolean
  present_address_line: string
  present_address: string
  postings: Posting[]
}

export type ProfileBody = Record<string, string | boolean | null>

export interface SignatoryPerson {
  user_id: string
  name_bn: string
  name_en: string
  designation_bn: string
  designation_en: string
  signature_file: string | null
}

export interface Signatory {
  title_bn: string
  title_en: string
  office_bn: string
  office_en: string
  plate: SignatoryPerson | null
  card: SignatoryPerson | null
  mushak: SignatoryPerson | null
  licence: SignatoryPerson | null
}
