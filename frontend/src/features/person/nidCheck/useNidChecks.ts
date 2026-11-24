import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { LastNidCheck } from './NidCheckPanel'

/** The recorded "Verify NID" checks of a person, newest first (result and field names only). */
export function useNidChecks(personId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ['person', personId, 'nid-checks'],
    queryFn: () => apiFetch<LastNidCheck[]>(`/person/persons/${personId}/nid-checks/`),
    enabled: enabled && !!personId,
    retry: false,
  })
}
