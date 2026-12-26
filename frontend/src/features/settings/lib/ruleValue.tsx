import type { TFunction } from 'i18next'
import { formatNumber } from '@/shared/i18n/format'
import type { Lang } from '@/shared/i18n/format'
import type { JsonSchema } from '../types'

export type ValueKind = 'integer' | 'boolean' | 'enum' | 'intList' | 'stringList' | 'object'

/** The editor widget a rule schema needs (the server validates the value again). */
export function schemaKind(schema: JsonSchema): ValueKind {
  if (schema.enum) return 'enum'
  if (schema.type === 'boolean') return 'boolean'
  if (schema.type === 'integer') return 'integer'
  if (schema.type === 'object') return 'object'
  if (schema.type === 'array') return schema.items?.type === 'integer' ? 'intList' : 'stringList'
  return 'stringList'
}

export function defaultFor(schema: JsonSchema): unknown {
  switch (schemaKind(schema)) {
    case 'integer':
      return schema.minimum ?? 0
    case 'boolean':
      return false
    case 'enum':
      return schema.enum?.[0] ?? ''
    case 'intList':
    case 'stringList':
      return []
    case 'object':
      return Object.fromEntries(
        Object.entries(schema.properties ?? {}).map(([k, s]) => [k, defaultFor(s)]),
      )
  }
}

const UNITS: Array<[string, string]> = [
  ['_WD', 'WD'],
  ['_DAYS', 'DAYS'],
  ['_YEARS', 'YEARS'],
  ['_MONTHS', 'MONTHS'],
  ['_KMH', 'KMH'],
  ['_DB', 'DB'],
  ['_HOURS', 'HOURS'],
  ['_AGE', 'AGE'],
]

function unitOf(code: string): string | null {
  return UNITS.find(([suffix]) => code.endsWith(suffix))?.[1] ?? null
}

/** The parts and the choices of a rule in words; one without a word stays as it is. */
export function ruleWord(word: string, t: TFunction): string {
  return t(`settings:rules.word.${word}`, { defaultValue: word })
}

/** A rule value in words, e.g. `30 working days`, `Yes`, `60, 30, 7`, `Limit: 5 · Mode: Warn`. */
export function formatRuleValue(code: string, value: unknown, lang: Lang, t: TFunction): string {
  if (typeof value === 'boolean') return t(`settings:rules.bool.${value}`)
  if (typeof value === 'number') {
    const unit = unitOf(code)
    const n = formatNumber(value, lang)
    return unit ? `${n} ${t(`settings:rules.unit.${unit}`)}` : n
  }
  if (typeof value === 'string') return ruleWord(value, t)
  if (Array.isArray(value)) {
    return value.map((v) => (typeof v === 'number' ? formatNumber(v, lang) : String(v))).join(', ')
  }
  if (value && typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(
        ([k, v]) =>
          `${ruleWord(k, t)}: ${typeof v === 'number' ? formatNumber(v, lang) : ruleWord(String(v), t)}`,
      )
      .join(' · ')
  }
  return ''
}

/** Parse `60, 30, 7` into numbers (undefined while a piece is not a whole number). */
export function parseIntList(text: string): number[] | undefined {
  const parts = text
    .split(',')
    .map((p) => p.trim())
    .filter((p) => p !== '')
  const nums = parts.map((p) => (/^-?\d+$/.test(p) ? Number(p) : NaN))
  return nums.some(Number.isNaN) ? undefined : nums
}

export function parseStringList(text: string): string[] {
  return text
    .split(',')
    .map((p) => p.trim())
    .filter((p) => p !== '')
}
