import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'

/** X16: which chassis protections are on (``GET /fleet/chassis-policy/``). */
export interface ChassisPolicyState {
  protections: Record<string, boolean>
  allow_unknown: boolean
  off: { key: string; bn: string; en: string }[]
}

export function useChassisPolicy(enabled = true) {
  return useQuery({
    queryKey: ['chassis-policy'],
    queryFn: () => apiFetch<ChassisPolicyState>('/fleet/chassis-policy/'),
    enabled,
    staleTime: 15_000,
  })
}

/** Tick or untick one switch: an ordinary, dated, audited setting change. */
export function useSetChassisSwitch() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { key: string; value: boolean; reason: string }) =>
      apiFetch(`/core/settings/${b.key}/versions/`, {
        method: 'POST',
        body: { value: b.value, reason: b.reason },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['settings'] })
      await qc.invalidateQueries({ queryKey: ['chassis-policy'] })
    },
  })
}

/** "Turn all protection off": every switch in one change. There is no "turn all on". */
export function useTurnAllChassisProtectionOff() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (reason: string) =>
      apiFetch<ChassisPolicyState & { changed: string[] }>('/fleet/chassis-policy/turn-all-off/', {
        method: 'POST',
        body: { reason },
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['settings'] })
      await qc.invalidateQueries({ queryKey: ['chassis-policy'] })
    },
  })
}
