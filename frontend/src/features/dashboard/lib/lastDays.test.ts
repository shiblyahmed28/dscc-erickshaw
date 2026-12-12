import { describe, expect, it } from 'vitest'
import { lastDays } from './lastDays'

describe('lastDays', () => {
  it('gives 14 days ending today, a quiet day as zero, and today last', () => {
    const trend = {
      metric: 'registrations',
      group: 'day',
      filters: {},
      points: [
        { bucket: '2026-12-10', value: 3 },
        { bucket: '2026-12-13', value: '5' },
        { bucket: '2026-11-01', value: 9 }, // before the window: left out
      ],
    } as never
    const days = lastDays(trend, '2026-12-13')
    expect(days).toHaveLength(14)
    expect(days[0]?.bucket).toBe('2026-11-30')
    expect(days[13]).toEqual({ bucket: '2026-12-13', value: 5 })
    expect(days.find((d) => d.bucket === '2026-12-11')?.value).toBe(0)
    expect(days.find((d) => d.bucket === '2026-12-10')?.value).toBe(3)
    expect(days.some((d) => d.bucket === '2026-11-01')).toBe(false)
  })
  it('works with no data at all', () => {
    expect(lastDays(undefined, '2026-12-13').every((d) => d.value === 0)).toBe(true)
  })
})
