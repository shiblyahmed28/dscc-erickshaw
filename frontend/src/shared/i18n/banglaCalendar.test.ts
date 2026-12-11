import { describe, expect, it } from 'vitest'
import { banglaDate, formatBanglaCalendar } from './banglaCalendar'

const at = (iso: string) => banglaDate(iso)

describe('the Bangladesh calendar helper', () => {
  it('starts the year on 14 April', () => {
    expect(at('2026-04-14')).toEqual({ year: 1433, month: 0, day: 1 })
    expect(at('2026-04-13')).toEqual({ year: 1432, month: 11, day: 30 })
  })

  it('starts Agrahayan on 15 November', () => {
    expect(at('2026-11-14')).toEqual({ year: 1433, month: 6, day: 30 }) // last of Kartik
    expect(at('2026-11-15')).toEqual({ year: 1433, month: 7, day: 1 })
    expect(at('2026-11-16')).toEqual({ year: 1433, month: 7, day: 2 })
  })

  it('counts 10 December as the 26th of Agrahayan', () => {
    expect(formatBanglaCalendar('2026-12-10', 'en')).toBe('26 Agrahayan 1433')
    expect(formatBanglaCalendar('2026-12-10', 'bn')).toBe('২৬ অগ্রহায়ণ ১৪৩৩')
  })

  it('goes on into the next Gregorian year (Poush and Magh)', () => {
    expect(at('2026-12-15')).toEqual({ year: 1433, month: 8, day: 1 })
    expect(at('2027-01-13')).toEqual({ year: 1433, month: 8, day: 30 })
    expect(at('2027-01-14')).toEqual({ year: 1433, month: 9, day: 1 })
    expect(at('2027-02-12')).toEqual({ year: 1433, month: 9, day: 30 })
    expect(at('2027-02-13')).toEqual({ year: 1433, month: 10, day: 1 })
  })

  it('gives Falgun 30 days in an ordinary year and 31 in a leap year', () => {
    expect(at('2027-03-14')).toEqual({ year: 1433, month: 10, day: 30 })
    expect(at('2027-03-15')).toEqual({ year: 1433, month: 11, day: 1 })
    // 2028 has a 29 February
    expect(at('2028-02-29')).toEqual({ year: 1434, month: 10, day: 17 })
    expect(at('2028-03-14')).toEqual({ year: 1434, month: 10, day: 31 })
    expect(at('2028-03-15')).toEqual({ year: 1434, month: 11, day: 1 })
  })

  it('reads a moment in Dhaka, not in UTC', () => {
    // 20:00 UTC on 14 April is already 15 April in Dhaka (UTC+6)
    expect(banglaDate(new Date('2026-04-14T20:00:00Z'))).toEqual({ year: 1433, month: 0, day: 2 })
  })

  it('gives a whole year of consecutive days', () => {
    let previous = at('2026-04-14')
    for (let i = 1; i < 365; i++) {
      const next = at(new Date(Date.UTC(2026, 3, 14 + i)).toISOString().slice(0, 10))
      const sameMonth = next.month === previous.month
      expect(sameMonth ? next.day : next.day).toBe(sameMonth ? previous.day + 1 : 1)
      previous = next
    }
  })
})
