/** Days left from today to the deadline (inclusive); negative when it has passed. */
export function daysLeft(deadline: string, today = new Date()): number {
  const end = new Date(`${deadline}T00:00:00`)
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  return Math.round((end.getTime() - start.getTime()) / 86_400_000)
}
