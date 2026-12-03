import { toAsciiDigits } from '@/shared/i18n/format'

/** The typed quota as a whole number of one or more, or null. Bangla digits count too. */
export function parseQuota(typed: string): number | null {
  const text = toAsciiDigits(typed.trim())
  const value = Number(text)
  return /^\d{1,7}$/.test(text) && value >= 1 && value <= 1_000_000 ? value : null
}
