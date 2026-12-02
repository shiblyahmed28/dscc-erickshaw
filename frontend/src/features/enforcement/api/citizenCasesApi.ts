import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'

export type CitizenCase = components['schemas']['CitizenCase']

export function useCitizenCases() {
  return useQuery({
    queryKey: ['citizen', 'cases'],
    queryFn: () => apiFetch<CitizenCase[]>('/citizen/cases/'),
  })
}
