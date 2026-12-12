import { addDays } from '@/features/settings/lib/dates'
import type { Trend } from '../types'

/** `days` consecutive days ending on `today`, every missing day counted as zero (the API leaves quiet days out). */
export function lastDays(trend: Trend | undefined, today: string, days = 14) {
  const byDay = new Map((trend?.points ?? []).map((p) => [p.bucket, Number(p.value)]))
  return Array.from({ length: days }, (_, i) => {
    const bucket = addDays(today, i - (days - 1))
    return { bucket, value: byDay.get(bucket) ?? 0 }
  })
}
