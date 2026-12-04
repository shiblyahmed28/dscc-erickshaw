/** The fields of the driving licence application form (X6.1), in the order they are shown. The
 * names are the server's (`apps/driving/application_form.py`). */

export type FieldKind = 'text' | 'long' | 'email' | 'tel' | 'select'

export interface FieldDef {
  name: string
  kind: FieldKind
  optional?: boolean
}

/** The personal section: who the applicant is. */
export const PERSONAL_FIELDS: FieldDef[] = [
  { name: 'name_bn', kind: 'text' },
  { name: 'name_en', kind: 'text' },
  { name: 'father_name', kind: 'text' },
  { name: 'mother_name', kind: 'text' },
  { name: 'mobile', kind: 'tel' },
  { name: 'email', kind: 'email', optional: true },
  { name: 'blood_group', kind: 'select' },
]

/** The address section: where the applicant lives (the licence states it). */
export const ADDRESS_FIELDS: FieldDef[] = [
  { name: 'address', kind: 'long' },
  { name: 'ward', kind: 'text' },
  { name: 'thana', kind: 'text' },
  { name: 'district', kind: 'text' },
  { name: 'post_code', kind: 'text' },
]

export type SectionName = 'personal' | 'address'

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
