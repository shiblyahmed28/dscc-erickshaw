/** Completed years on `today` for an ISO date of birth (null when the date is not valid yet). */
export function ageOn(dob: string, today: Date = new Date()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dob)) return null
  const [y, m, d] = dob.split('-').map(Number) as [number, number, number]
  let years = today.getFullYear() - y
  if (today.getMonth() + 1 < m || (today.getMonth() + 1 === m && today.getDate() < d)) years -= 1
  return years >= 0 ? years : null
}
