/** The round stamp of a file: the step it is at out of all the steps ("ধাপ ৩ / ৬"). */
export function stepOf(
  steps: { step_no: number; status: string }[] | undefined,
): { n: number; m: number } | null {
  if (!steps || steps.length === 0) return null
  const active = steps.find((s) => s.status === 'ACTIVE')
  const n = active ? active.step_no : steps.filter((s) => s.status === 'DONE').length
  return { n, m: steps.length }
}
