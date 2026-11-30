import type { components } from '@/shared/api/schema'

type S = components['schemas']

// Response shapes come straight from the generated API schema (the contract frozen in P2.4).
export type VehicleProfile = S['VehicleProfile']
export type OwnerSummary = S['OwnerSummary']
export type ProfileRenewal = S['ProfileRenewalRow']
export type DriverSummary = S['DriverSummary']
export type TimelinePage = S['TimelinePage']
export type TimelineItem = S['TimelineItemOut']
export type NidMeterData = S['NidMeter']

export interface SearchResults {
  persons: Array<{
    id: string
    name_bn: string
    name_en: string
    nid_masked: string
    owner_no: string | null
    driver_no: string | null
    link: string
  }>
  vehicles: Array<{
    id: string
    chassis_no: string
    motor_no: string
    status: string
    zone: string | null
    plate_no_bn?: string | null
    plate_no_en?: string | null
    link: string
  }>
  applications: Array<{
    id: string
    application_no: string
    state: string
    type: string
    link: string
  }>
}

export interface CardLink {
  url: string
  expires_at: string
  card_no: string
  version: number
  status: string
}
