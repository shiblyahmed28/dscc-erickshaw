/** The fields of the manufacturer application form (X5.1), in the order they are shown. The names
 * are the server's (`apps/manufacturing/application_form.py`). */
export type FieldKind = 'text' | 'long' | 'number' | 'email' | 'tel'

export interface FieldDef {
  name: string
  kind: FieldKind
  optional?: boolean
}

export const COMPANY_FIELDS: FieldDef[] = [
  { name: 'name_bn', kind: 'text' },
  { name: 'name_en', kind: 'text' },
  { name: 'trade_licence_no', kind: 'text' },
  { name: 'tin_no', kind: 'text' },
  { name: 'bin_no', kind: 'text' },
  { name: 'rjsc_no', kind: 'text' },
  { name: 'address', kind: 'long' },
  { name: 'factory_address', kind: 'long' },
  { name: 'contact_name', kind: 'text' },
  { name: 'contact_mobile', kind: 'tel' },
  { name: 'contact_email', kind: 'email' },
  { name: 'website', kind: 'text', optional: true },
]

export const MODEL_FIELDS: FieldDef[] = [
  { name: 'model_name', kind: 'text' },
  { name: 'length_mm', kind: 'number' },
  { name: 'width_mm', kind: 'number' },
  { name: 'height_mm', kind: 'number' },
  { name: 'wheelbase_mm', kind: 'number' },
  { name: 'weight_kg', kind: 'number' },
  { name: 'motor_make', kind: 'text' },
  { name: 'motor_model', kind: 'text' },
  { name: 'motor_power_w', kind: 'number' },
  { name: 'controller', kind: 'text' },
  { name: 'battery_voltage_v', kind: 'number' },
  { name: 'battery_capacity_ah', kind: 'number' },
  { name: 'charger', kind: 'text' },
  { name: 'brakes', kind: 'long' },
  { name: 'lights', kind: 'long' },
  { name: 'horn_db', kind: 'number' },
  { name: 'speed_limiter_kmh', kind: 'number' },
]

/** A company's request for a larger quota (X5.3). */
export const QUOTA_FIELDS: FieldDef[] = [
  { name: 'requested', kind: 'number' },
  { name: 'reason', kind: 'long', optional: true },
]

export type Values = Record<string, string>

export function asText(section: Record<string, unknown> | undefined): Values {
  const out: Values = {}
  for (const [key, value] of Object.entries(section ?? {}))
    if (typeof value === 'string' || typeof value === 'number') out[key] = String(value)
  return out
}

/** A half-filled section may be saved: empty fields are left out. */
export function filled(values: Values): Values {
  return Object.fromEntries(Object.entries(values).filter(([, v]) => v.trim() !== ''))
}
