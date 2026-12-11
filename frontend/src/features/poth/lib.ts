/** The first letter of each of the first two words of a name. */
export function initials(name: string): string {
  return (
    name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((w) => Array.from(w)[0] ?? '')
      .join('') || '–'
  )
}

/** Whole days since an ISO time, never below zero (Dhaka days). */
export function ageDays(iso: string, now = Date.now()): number {
  return Math.max(0, Math.floor((now - Date.parse(iso)) / 86_400_000))
}

/** Whole days from today (Dhaka) to a date; negative once it has passed. */
export function daysLeft(iso: string, now = Date.now()): number {
  const today = new Date(now + 6 * 3_600_000).toISOString().slice(0, 10)
  return Math.round((Date.parse(iso.slice(0, 10)) - Date.parse(today)) / 86_400_000)
}
