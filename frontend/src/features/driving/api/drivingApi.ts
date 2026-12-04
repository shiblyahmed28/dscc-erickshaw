import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** What the driving form offers (X6.1): the blood groups, the papers the settings ask for and
 * the minimum age. The server reads them from the settings at use time. */
export interface DrivingFormOptions {
  blood_groups: string[]
  required_documents: string[]
  optional_documents: string[]
  minimum_age: number
  sections: string[]
}

const ROOT = '/driving/'

/** The citizen's own options: the same list, reachable without a staff permission. */
export function useDrivingOptions() {
  return useQuery({
    queryKey: ['driving', 'options'],
    queryFn: () => apiFetch<DrivingFormOptions>(`${ROOT}citizen/options/`),
  })
}

/** The staff screen's options (the blood groups and the papers). */
export function useStaffDrivingOptions(enabled = true) {
  return useQuery({
    queryKey: ['driving', 'staff-options'],
    queryFn: () => apiFetch<DrivingFormOptions>(`${ROOT}options/`),
    enabled,
  })
}
