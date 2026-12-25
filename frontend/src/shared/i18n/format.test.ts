import { describe, expect, it } from 'vitest'
import {
  formatDate,
  formatDateTime,
  formatMoney,
  formatNumber,
  formatPlate,
  formatZone,
  pickLang,
  toBnDigits,
} from './format'

describe('toBnDigits', () => {
  it('converts every digit and leaves other characters', () => {
    expect(toBnDigits('0123456789')).toBe('০১২৩৪৫৬৭৮৯')
    expect(toBnDigits('A-12/34')).toBe('A-১২/৩৪')
    expect(toBnDigits(128)).toBe('১২৮')
  })
})

describe('formatNumber', () => {
  it('uses Indian grouping', () => {
    expect(formatNumber(999, 'en')).toBe('999')
    expect(formatNumber(1000, 'en')).toBe('1,000')
    expect(formatNumber(100000, 'en')).toBe('1,00,000')
    expect(formatNumber(1234567, 'en')).toBe('12,34,567')
    expect(formatNumber(123456789, 'en')).toBe('12,34,56,789')
  })
  it('uses Bangla digits for bn', () => {
    expect(formatNumber(128, 'bn')).toBe('১২৮')
    expect(formatNumber(1234567, 'bn')).toBe('১২,৩৪,৫৬৭')
  })
  it('handles zero, negatives, decimals and bad input', () => {
    expect(formatNumber(0, 'en')).toBe('0')
    expect(formatNumber(-1234567, 'en')).toBe('-12,34,567')
    expect(formatNumber(1234.5, 'en', { decimals: 2 })).toBe('1,234.50')
    expect(formatNumber('12345', 'en')).toBe('12,345')
    expect(formatNumber(Number.NaN, 'en')).toBe('')
  })
})

describe('formatMoney', () => {
  it('formats plain amounts', () => {
    expect(formatMoney(1250000, 'bn')).toBe('৳ ১২,৫০,০০০')
    expect(formatMoney(1250000, 'en')).toBe('৳ 12,50,000')
    expect(formatMoney('8000.00', 'en')).toBe('৳ 8,000')
    expect(formatMoney(8000.5, 'en')).toBe('৳ 8,000.50')
  })
  it('formats compact crore and lakh', () => {
    expect(formatMoney(33_600_000, 'bn', { compact: true })).toBe('৳ ৩.৩৬ কোটি')
    expect(formatMoney(33_600_000, 'en', { compact: true })).toBe('৳ 3.36 cr')
    expect(formatMoney(250_000, 'bn', { compact: true })).toBe('৳ ২.৫ লাখ')
    expect(formatMoney(250_000, 'en', { compact: true })).toBe('৳ 2.5 lakh')
    expect(formatMoney(10_000_000, 'en', { compact: true })).toBe('৳ 1 cr')
  })
  it('does not compact below one lakh and handles zero and negatives', () => {
    expect(formatMoney(99_999, 'en', { compact: true })).toBe('৳ 99,999')
    expect(formatMoney(0, 'en')).toBe('৳ 0')
    expect(formatMoney(-5000, 'en')).toBe('-৳ 5,000')
  })
})

describe('formatDate', () => {
  it('formats date-only strings without timezone shifts', () => {
    expect(formatDate('2026-11-20', 'bn')).toBe('২০ নভেম্বর ২০২৬')
    expect(formatDate('2026-11-20', 'en')).toBe('20 Nov 2026')
    expect(formatDate('2026-01-05', 'en', 'numeric')).toBe('05/01/2026')
    expect(formatDate('2026-01-05', 'bn', 'numeric')).toBe('০৫/০১/২০২৬')
  })
  it('converts timestamps to Asia/Dhaka (UTC+6)', () => {
    // 20:00 UTC on the 19th is 02:00 on the 20th in Dhaka.
    expect(formatDate('2026-11-19T20:00:00Z', 'en')).toBe('20 Nov 2026')
    expect(formatDateTime('2026-11-20T04:30:00Z', 'en')).toBe('20 Nov 2026, 10:30')
    expect(formatDateTime('2026-11-20T04:30:00Z', 'bn')).toBe('২০ নভেম্বর ২০২৬, ১০:৩০')
  })
  it('returns an empty string for invalid input', () => {
    expect(formatDate('not-a-date', 'en')).toBe('')
    expect(formatDateTime('nope', 'bn')).toBe('')
  })
})

describe('formatPlate', () => {
  const plate = { areaBn: 'ঢাকা দক্ষিণ-গ', areaEn: 'Dhaka South-GA', serial: 42 }
  it('pads the serial and localises digits', () => {
    expect(formatPlate(plate, 'bn')).toBe('ঢাকা দক্ষিণ-গ-০০৪২')
    expect(formatPlate(plate, 'en')).toBe('Dhaka South-GA-0042')
  })
})

describe('pickLang', () => {
  const obj = { name_bn: 'ঢাকা', name_en: 'Dhaka', alt_bn: '', alt_en: 'Only EN' }
  it('picks the requested language', () => {
    expect(pickLang(obj, 'name', 'bn')).toBe('ঢাকা')
    expect(pickLang(obj, 'name', 'en')).toBe('Dhaka')
  })
  it('falls back to the other language when blank', () => {
    expect(pickLang(obj, 'alt', 'bn')).toBe('Only EN')
    expect(pickLang({ x_bn: 'শুধু বাংলা', x_en: '' }, 'x', 'en')).toBe('শুধু বাংলা')
    expect(pickLang({}, 'missing', 'en')).toBe('')
  })
})

describe('formatZone', () => {
  it('writes a zone code in words and leaves any other code alone', () => {
    expect(formatZone('Z2', 'bn')).toBe('অঞ্চল ২')
    expect(formatZone('Z2', 'en')).toBe('Zone 2')
    expect(formatZone('NORTH', 'bn')).toBe('NORTH')
    expect(formatZone(null, 'bn')).toBe('')
  })
})
