/** The fields of the garage and charging point licence application form (X7.1), in the order
 * they are shown. The names are the server's (`apps/garage/application_form.py`). */

export type FieldKind =
  'text' | 'long' | 'email' | 'tel' | 'number' | 'decimal' | 'select' | 'check'

export interface FieldDef {
  name: string
  kind: FieldKind
  optional?: boolean
  /** Optional until this tick is on: the server then asks for it. */
  requiredWith?: string
  /** The choices of a ``select`` field: the values the server accepts. */
  choices?: string[]
}

/** The request section: what the applicant wants and how they hold the premises. The two ticks
 * come first: the rest of the form follows them. */
export const REQUEST_FIELDS: FieldDef[] = [
  { name: 'wants_garage', kind: 'check' },
  { name: 'wants_charging', kind: 'check' },
  { name: 'ownership', kind: 'select' },
  { name: 'ownership_document_no', kind: 'text' },
]

/** The premises section: the pin, the ward, the address and the area. */
export const PREMISES_FIELDS: FieldDef[] = [
  { name: 'name_bn', kind: 'text' },
  { name: 'name_en', kind: 'text' },
  { name: 'lat', kind: 'number' },
  { name: 'lon', kind: 'number' },
  { name: 'address', kind: 'long' },
  { name: 'area', kind: 'text', optional: true },
  { name: 'address_line', kind: 'text', optional: true },
  { name: 'ward_override_reason', kind: 'long', optional: true },
]

/** The garage section: the capacity and the trade licence. */
export const GARAGE_FIELDS: FieldDef[] = [
  { name: 'capacity', kind: 'number' },
  { name: 'trade_licence_no', kind: 'text' },
]

/** The charging section (Rule 11(5), (6) and (7)). */
export const CHARGING_FIELDS: FieldDef[] = [
  { name: 'charger_count', kind: 'number' },
  { name: 'charger_power_kw', kind: 'decimal' },
  { name: 'charger_type', kind: 'select' },
  { name: 'has_electricity_connection', kind: 'check' },
  { name: 'electricity_meter_no', kind: 'text', requiredWith: 'has_electricity_connection' },
  { name: 'electricity_provider', kind: 'text', requiredWith: 'has_electricity_connection' },
  { name: 'uses_solar', kind: 'check' },
  { name: 'has_net_metering', kind: 'check' },
  { name: 'government_approval_no', kind: 'text', optional: true },
]

/** The safety section: the fire safety and the battery storage and disposal. */
export const SAFETY_FIELDS: FieldDef[] = [
  { name: 'has_fire_extinguishers', kind: 'check' },
  { name: 'fire_extinguisher_count', kind: 'number', optional: true },
  { name: 'has_emergency_exit', kind: 'check' },
  { name: 'battery_storage_arrangement', kind: 'long' },
  { name: 'battery_disposal_arrangement', kind: 'long' },
]

export type SectionName = 'request' | 'premises' | 'garage' | 'charging' | 'safety'

export type Values = Record<string, string>

/** The section values as text: a number or a boolean becomes its text. */
export function asText(section: Record<string, unknown> | undefined): Values {
  const out: Values = {}
  for (const [key, value] of Object.entries(section ?? {})) {
    if (typeof value === 'string' || typeof value === 'number') out[key] = String(value)
    else if (typeof value === 'boolean') out[key] = value ? 'true' : 'false'
  }
  return out
}

/** A half-filled section may be saved: empty fields are left out. A checkbox that is not
 * ticked is still written (``false``) — the server needs to know it was asked. */
export function filled(values: Values, checks: string[] = []): Values {
  const out: Values = {}
  for (const [key, value] of Object.entries(values)) {
    if (value.trim() === '') continue
    if (checks.includes(key)) {
      out[key] = value === 'true' ? 'true' : 'false'
      continue
    }
    out[key] = value
  }
  return out
}

/** The names of the checkboxes of a section: they are written even when they are false. */
export function checkNames(fields: FieldDef[]): string[] {
  return fields.filter((f) => f.kind === 'check').map((f) => f.name)
}
