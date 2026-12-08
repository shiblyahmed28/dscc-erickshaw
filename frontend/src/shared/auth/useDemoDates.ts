import { useMe } from './useMe'

/** TEMPORARY (ADR-X93): true while the System setting "Demo: inspections on any date" is on, so
 * the screens offer past dates and let a visit be finished before its day. */
export function useDemoDates(): boolean {
  return Boolean(useMe().data?.demo_any_inspection_date)
}
