import { toAsciiDigits } from '@/shared/i18n/format'
import type { Tariff, TariffInput } from './api/rideApi'

/** The numbers of a tariff in the order of the form. */
export const NUMBER_FIELDS = [
  'base_fare',
  'base_km',
  'per_km',
  'min_fare',
  'booking_fee',
  'prebook_fee',
  'per_wait_min',
  'free_wait_min',
  'cancel_fee_after_arrival',
] as const
export type NumberField = (typeof NUMBER_FIELDS)[number]

export type TariffForm = Record<NumberField, string> & {
  effective_from: string // as a datetime-local field has it, in Dhaka's time
  night_start: string
  night_end: string
  night_multiplier: string
  rounding: string
  note: string
  zones: Record<string, string>
}

const DHAKA_MS = 6 * 60 * 60 * 1000

/** "2027-01-05T22:00" in Dhaka for a moment. */
export function dhakaField(at: string | Date): string {
  return new Date(new Date(at).getTime() + DHAKA_MS).toISOString().slice(0, 16)
}

export const dhakaMoment = (field: string): string => `${field}:00+06:00`

export function blankForm(now: Date): TariffForm {
  return {
    effective_from: dhakaField(new Date(now.getTime() + 24 * 60 * 60 * 1000)),
    base_fare: '',
    base_km: '',
    per_km: '',
    min_fare: '',
    booking_fee: '0',
    prebook_fee: '0',
    per_wait_min: '0',
    free_wait_min: '0',
    cancel_fee_after_arrival: '0',
    night_start: '22:00',
    night_end: '06:00',
    night_multiplier: '1',
    rounding: '5',
    note: '',
    zones: {},
  }
}

/** A version's numbers in the form. A copy (a new draft from an old version) starts tomorrow. */
export function formOf(tariff: Tariff, copyAt?: Date): TariffForm {
  return {
    ...blankForm(copyAt ?? new Date(tariff.effective_from)),
    ...(copyAt ? {} : { effective_from: dhakaField(tariff.effective_from) }),
    base_fare: tariff.base_fare,
    base_km: tariff.base_km,
    per_km: tariff.per_km,
    min_fare: tariff.min_fare,
    booking_fee: tariff.booking_fee,
    prebook_fee: tariff.prebook_fee,
    per_wait_min: tariff.per_wait_min,
    free_wait_min: String(tariff.free_wait_min),
    cancel_fee_after_arrival: tariff.cancel_fee_after_arrival,
    night_start: tariff.night_start.slice(0, 5),
    night_end: tariff.night_end.slice(0, 5),
    night_multiplier: tariff.night_multiplier,
    rounding: String(tariff.rounding),
    note: copyAt ? '' : tariff.note,
    zones: { ...(tariff.zone_multiplier as Record<string, string>) },
  }
}

const clean = (text: string): string => toAsciiDigits(text).trim()
const isNumber = (text: string): boolean => /^\d+(\.\d{1,2})?$/.test(clean(text))

/** The fields that are not a number yet (Bangla digits are fine). */
export function badFields(form: TariffForm): string[] {
  const bad: string[] = NUMBER_FIELDS.filter((f) =>
    f === 'free_wait_min' ? !/^\d+$/.test(clean(form[f])) : !isNumber(form[f]),
  )
  if (!isNumber(form.night_multiplier) || Number(clean(form.night_multiplier)) < 1)
    bad.push('night_multiplier')
  if (!form.effective_from) bad.push('effective_from')
  if (!form.night_start) bad.push('night_start')
  if (!form.night_end) bad.push('night_end')
  for (const [zone, value] of Object.entries(form.zones))
    if (value.trim() !== '' && !isNumber(value)) bad.push(`zone:${zone}`)
  return bad
}

/** The request body, or null while something is missing. */
export function bodyOf(form: TariffForm): TariffInput | null {
  if (badFields(form).length > 0) return null
  const zones = Object.entries(form.zones)
    .map(([zone, value]) => [zone, clean(value)] as const)
    .filter(([, value]) => value !== '')
  return {
    effective_from: dhakaMoment(form.effective_from),
    base_fare: clean(form.base_fare),
    base_km: clean(form.base_km),
    per_km: clean(form.per_km),
    min_fare: clean(form.min_fare),
    booking_fee: clean(form.booking_fee),
    prebook_fee: clean(form.prebook_fee),
    per_wait_min: clean(form.per_wait_min),
    free_wait_min: Number(clean(form.free_wait_min)),
    cancel_fee_after_arrival: clean(form.cancel_fee_after_arrival),
    night_start: form.night_start,
    night_end: form.night_end,
    night_multiplier: clean(form.night_multiplier),
    rounding: Number(form.rounding) as TariffInput['rounding'],
    note: form.note.trim(),
    zone_multiplier: Object.fromEntries(zones),
  }
}
