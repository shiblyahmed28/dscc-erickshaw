import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

export type BackendStatus = 'checking' | 'ok' | 'down'

/** Polls /api/v1/health/live/ for the footer status dot. */
export function useBackendStatus(): BackendStatus {
  const q = useQuery({
    queryKey: ['health', 'live'],
    queryFn: () => apiFetch<{ status: string }>('/health/live/', { timeoutMs: 5000 }),
    refetchInterval: 60_000,
    retry: false,
  })
  if (q.isPending) return 'checking'
  return q.isSuccess ? 'ok' : 'down'
}
