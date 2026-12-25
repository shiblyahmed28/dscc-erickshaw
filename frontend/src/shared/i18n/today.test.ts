import { describe, expect, it } from 'vitest'
import { todayInDhaka } from './today'

describe('todayInDhaka', () => {
  it('is the day in Dhaka, also in the early morning when UTC is still on the day before', () => {
    expect(todayInDhaka(new Date('2026-12-25T19:30:00Z'))).toBe('2026-12-26') // 01:30 in Dhaka
    expect(todayInDhaka(new Date('2026-12-26T10:00:00Z'))).toBe('2026-12-26')
  })
})
