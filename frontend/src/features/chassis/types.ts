import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Chassis = S['Chassis']
export type ChassisBatch = S['ChassisBatch']
export type ChassisPhoto = S['ChassisPhoto']
export type Battery = S['Battery']
export type VehicleBattery = S['VehicleBattery']
export type ChassisStatus = S['ChassisStatusEnum']

export const CHASSIS_STATUSES: ChassisStatus[] = ['AVAILABLE', 'RESERVED', 'USED', 'BLOCKED']
export const BATTERY_TYPES = ['LEAD_ACID', 'LITHIUM_ION', 'LIFEPO4', 'OTHER'] as const
export type BatteryType = (typeof BATTERY_TYPES)[number]
export const CHASSIS_PHOTO_VIEWS = [
  'FRONT',
  'BACK',
  'LEFT',
  'RIGHT',
  'CHASSIS_PLATE',
  'OTHER',
] as const
export type ChassisPhotoView = (typeof CHASSIS_PHOTO_VIEWS)[number]

/** Battery fields as the forms hold them (strings; empty = not given). */
export interface BatteryForm {
  type: BatteryType
  capacity_ah: string
  voltage_v: string
  brand: string
  serial_no: string
  purchase_date: string
  weight_kg: string
  count: string
}

export const EMPTY_BATTERY: BatteryForm = {
  type: 'LITHIUM_ION',
  capacity_ah: '',
  voltage_v: '',
  brand: '',
  serial_no: '',
  purchase_date: '',
  weight_kg: '',
  count: '1',
}

export function batteryBody(b: BatteryForm): Record<string, unknown> {
  return {
    type: b.type,
    capacity_ah: b.capacity_ah || null,
    voltage_v: b.voltage_v || null,
    brand: b.brand,
    serial_no: b.serial_no,
    purchase_date: b.purchase_date || null,
    weight_kg: b.weight_kg || null,
    count: Number(b.count) || 1,
  }
}

export function batteryForm(b: Battery | null): BatteryForm {
  if (!b) return EMPTY_BATTERY
  return {
    type: b.type as BatteryType,
    capacity_ah: b.capacity_ah ?? '',
    voltage_v: b.voltage_v ?? '',
    brand: b.brand,
    serial_no: b.serial_no,
    purchase_date: b.purchase_date ?? '',
    weight_kg: b.weight_kg ?? '',
    count: String(b.count),
  }
}

/** True when nothing but the default type and count was filled in. */
export function isBatteryBlank(b: BatteryForm): boolean {
  return (
    !b.capacity_ah && !b.voltage_v && !b.brand && !b.serial_no && !b.purchase_date && !b.weight_kg
  )
}
