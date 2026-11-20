import { describe, expect, it } from 'vitest'
import { ageOn } from './age'

describe('ageOn', () => {
  it('counts completed years', () => {
    expect(ageOn('2008-11-21', new Date(2026, 10, 20))).toBe(17) // turns 18 tomorrow
    expect(ageOn('2008-11-20', new Date(2026, 10, 20))).toBe(18)
    expect(ageOn('1990-05-01', new Date(2026, 10, 20))).toBe(36)
  })
  it('is null for an unfinished or future date', () => {
    expect(ageOn('')).toBeNull()
    expect(ageOn('19900')).toBeNull()
    expect(ageOn('2999-01-01', new Date(2026, 10, 20))).toBeNull()
  })
})
