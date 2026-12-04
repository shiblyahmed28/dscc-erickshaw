import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** What the garage and charging point form offers (X7.1): the charger types, the ownership
 * bases, the papers the settings ask for and the per-NID limits. The server reads them from the
 * settings at use time. */
export interface GarageFormOptions {
  charger_types: string[]
  ownership_bases: string[]
  required_documents: string[]
  optional_documents: string[]
  /** The papers each tick asks for (the charging station's own are here). */
  documents_of_wants: Record<string, string[]>
  sections: string[]
  sections_of_wants: Record<string, string[]>
  limits: Record<string, { kind: string; limit: number; mode: string }>
}

const ROOT = '/garage/'

/** The citizen's own options: the same list, reachable without a staff permission. */
export function useGarageOptions() {
  return useQuery({
    queryKey: ['garage', 'options'],
    queryFn: () => apiFetch<GarageFormOptions>(`${ROOT}citizen/options/`),
  })
}

/** The staff screen's options (the same list, read with the staff permission). */
export function useStaffGarageOptions(enabled = true) {
  return useQuery({
    queryKey: ['garage', 'staff-options'],
    queryFn: () => apiFetch<GarageFormOptions>(`${ROOT}options/`),
    enabled,
  })
}
