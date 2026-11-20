import { describe, expect, it } from 'vitest'
import { nidState, normaliseNid } from './nid'

describe('normaliseNid', () => {
  it('converts Bangla digits and drops spaces and dashes', () => {
    expect(normaliseNid('৯৯৯১২৩৪৫৬৭')).toBe('9991234567')
    expect(normaliseNid(' 999 123-4567 ')).toBe('9991234567')
    expect(normaliseNid('৯৯৯ ১২৩৪-৫৬৭')).toBe('9991234567')
  })
  it('keeps other characters so validation can refuse them', () => {
    expect(normaliseNid('99x1')).toBe('99x1')
  })
})

describe('nidState', () => {
  it('accepts 10, 13 and 17 digits only', () => {
    expect(nidState('').state).toBe('empty')
    expect(nidState('999123').state).toBe('partial')
    for (const n of ['9991234567', '9991234567890', '99912345678901234']) {
      expect(nidState(n).state).toBe('valid')
    }
    expect(nidState('99912345678').state).toBe('partial') // 11: still typing
    expect(nidState('999123456789012345').state).toBe('invalid') // 18
    expect(nidState('999abc4567').state).toBe('invalid')
  })
})
