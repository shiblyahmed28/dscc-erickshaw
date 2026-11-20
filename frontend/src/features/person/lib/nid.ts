/** NID handling in the browser: the same rules as the server (apps/core/pii.py), for feedback only.
 *  The server stays the authority. The NID is never logged, stored or put in a URL here. */

export const NID_LENGTHS = [10, 13, 17] as const

const BANGLA = '০১২৩৪৫৬৭৮৯'

/** ASCII digits only: Bangla digits converted, spaces and dashes dropped. */
export function normaliseNid(raw: string): string {
  let out = ''
  for (const ch of raw) {
    const bn = BANGLA.indexOf(ch)
    if (bn >= 0) out += String(bn)
    else if (ch !== ' ' && ch !== '-' && ch !== '‌' && ch !== '‍' && ch !== ' ') {
      out += ch
    }
  }
  return out
}

export type NidState = 'empty' | 'partial' | 'valid' | 'invalid'

export function nidState(raw: string): { digits: string; state: NidState } {
  const digits = normaliseNid(raw)
  if (digits === '') return { digits, state: 'empty' }
  if (!/^\d+$/.test(digits)) return { digits, state: 'invalid' }
  if ((NID_LENGTHS as readonly number[]).includes(digits.length)) return { digits, state: 'valid' }
  return { digits, state: digits.length > 17 ? 'invalid' : 'partial' }
}
