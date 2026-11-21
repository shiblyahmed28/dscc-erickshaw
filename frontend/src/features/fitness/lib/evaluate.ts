import type { InspectionItem, InspectionResultCode } from '../types'

export interface Entry {
  passed: boolean | null
  measured: number | null
}

/**
 * Live preview of one item, mirroring the server: a measured item fails above its limit whatever the
 * inspector ticked. The server computes the real result when the inspection is completed.
 */
export function itemState(item: InspectionItem, e: Entry): 'pass' | 'fail' | 'open' {
  const limit = item.limit_value ?? item.limit
  const over =
    item.measure_unit !== '' && limit !== null && e.measured !== null && e.measured > limit
  if (over) return 'fail'
  if (e.passed === null) return 'open'
  return e.passed ? 'pass' : 'fail'
}

export interface Preview {
  result: InspectionResultCode | 'INCOMPLETE'
  failed: string[]
  missing: string[]
}

/** PASS only when every mandatory item passes; INCOMPLETE while a mandatory item has no answer. */
export function previewResult(items: InspectionItem[], entries: Record<string, Entry>): Preview {
  const failed: string[] = []
  const missing: string[] = []
  for (const item of items) {
    const e = entries[item.code] ?? { passed: null, measured: null }
    const state = itemState(item, e)
    if (state === 'fail') failed.push(item.code)
    else if (state === 'open' && item.is_mandatory) missing.push(item.code)
    else if (item.measure_unit && e.measured === null && item.is_mandatory) missing.push(item.code)
  }
  if (failed.length > 0) return { result: 'FAIL', failed, missing }
  if (missing.length > 0) return { result: 'INCOMPLETE', failed, missing }
  return { result: 'PASS', failed, missing }
}
