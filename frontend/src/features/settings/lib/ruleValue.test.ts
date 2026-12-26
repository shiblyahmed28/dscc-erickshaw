import type { TFunction } from 'i18next'
import { describe, expect, it } from 'vitest'
import i18n from '@/shared/i18n'
import { addDays, daysInMonth, isoDate, todayDhaka, weekday } from './dates'
import { defaultFor, formatRuleValue, parseIntList, parseStringList, schemaKind } from './ruleValue'

const t = i18n.t.bind(i18n) as unknown as TFunction

describe('schemaKind', () => {
  it('picks the widget from the JSON schema', () => {
    expect(schemaKind({ type: 'integer' })).toBe('integer')
    expect(schemaKind({ type: 'boolean' })).toBe('boolean')
    expect(schemaKind({ enum: ['a', 'b'] })).toBe('enum')
    expect(schemaKind({ type: 'array', items: { type: 'integer' } })).toBe('intList')
    expect(schemaKind({ type: 'array', items: { type: 'string' } })).toBe('stringList')
    expect(schemaKind({ type: 'object', properties: {} })).toBe('object')
  })

  it('builds a default value for each kind', () => {
    expect(defaultFor({ type: 'integer', minimum: 1 })).toBe(1)
    expect(defaultFor({ type: 'boolean' })).toBe(false)
    expect(defaultFor({ enum: ['WARN', 'BLOCK'] })).toBe('WARN')
    expect(defaultFor({ type: 'array', items: { type: 'integer' } })).toEqual([])
    expect(
      defaultFor({
        type: 'object',
        properties: { limit: { type: 'integer', minimum: 1 }, mode: { enum: ['WARN', 'BLOCK'] } },
      }),
    ).toEqual({ limit: 1, mode: 'WARN' })
  })
})

describe('formatRuleValue', () => {
  it('writes numbers with their unit and Bangla digits', async () => {
    await i18n.changeLanguage('bn')
    expect(formatRuleValue('DECISION_SLA_WD', 30, 'bn', t)).toBe('৩০ কার্যদিবস')
    expect(formatRuleValue('MAX_SPEED_KMH', 25, 'bn', t)).toBe('২৫ কিমি/ঘণ্টা')
    expect(formatRuleValue('INSURANCE_REQUIRED', false, 'bn', t)).toBe('না')
    expect(formatRuleValue('RENEWAL_REMINDER_DAYS', [60, 30, 7], 'bn', t)).toBe('৬০, ৩০, ৭')
    expect(formatRuleValue('MAX_REG_PER_NID', { mode: 'WARN', limit: 5 }, 'bn', t)).toBe(
      'সীমা: ৫ · পদ্ধতি: সতর্কতা',
    )
  })

  it('and in English', async () => {
    await i18n.changeLanguage('en')
    expect(formatRuleValue('REG_VALIDITY_YEARS', 12, 'en', t)).toBe('12 years')
    expect(formatRuleValue('HORN_MAX_DB', 40, 'en', t)).toBe('40 dB')
    expect(formatRuleValue('MIN_AGE', 18, 'en', t)).toBe('18 years')
    expect(formatRuleValue('INSURANCE_REQUIRED', true, 'en', t)).toBe('Yes')
    expect(formatRuleValue('NID_VERIFY_MODE', 'manual', 'en', t)).toBe('By an officer')
    expect(formatRuleValue('REFUNDABLE_FEE_CODES', ['REG_2P', 'REG_4P'], 'en', t)).toBe(
      'REG_2P, REG_4P',
    )
    expect(formatRuleValue('X', null, 'en', t)).toBe('')
  })
})

describe('list parsing', () => {
  it('parses whole numbers and rejects anything else', () => {
    expect(parseIntList('60, 30,7')).toEqual([60, 30, 7])
    expect(parseIntList('')).toEqual([])
    expect(parseIntList('60, x')).toBeUndefined()
    expect(parseIntList('1.5')).toBeUndefined()
    expect(parseStringList(' REG_2P , ,REG_4P ')).toEqual(['REG_2P', 'REG_4P'])
  })
})

describe('dates', () => {
  it('works in the Dhaka calendar', () => {
    expect(todayDhaka(new Date('2026-11-20T20:30:00Z'))).toBe('2026-11-21') // 02:30 in Dhaka
    expect(todayDhaka(new Date('2026-11-20T05:00:00Z'))).toBe('2026-11-20')
    expect(addDays('2026-11-30', 1)).toBe('2026-12-01')
    expect(addDays('2026-03-01', -1)).toBe('2026-02-28')
    expect(weekday('2026-11-20')).toBe(5) // a Friday (Sunday = 0)
    expect(daysInMonth(2026, 2)).toBe(28)
    expect(daysInMonth(2028, 2)).toBe(29)
    expect(isoDate(2026, 3, 7)).toBe('2026-03-07')
  })
})
