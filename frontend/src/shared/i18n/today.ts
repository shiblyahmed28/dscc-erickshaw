/** Today's date in Dhaka (YYYY-MM-DD). `toISOString()` gives the UTC day, which is yesterday between
 * midnight and six in the morning in Dhaka. */
export function todayInDhaka(now = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(now)
}
