import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { LicenceApp } from '@/features/licenceApps/api/licenceAppApi'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'

/** X5.3: the company's own applications in the manufacturer portal: renewal, a new model, a
 * larger quota. */
type S = components['schemas']
export type PortalOverview = S['PortalOverview']
export type PortalModelRow = S['PortalModelRow']
export type PortalStartKind = S['PortalStartInputKindEnum']

const ROOT = '/manufacturing/portal/applications/'

export interface PayChannel {
  code: string
  name_bn: string
  name_en: string
}

export function usePortalOverview() {
  return useQuery({
    queryKey: ['portal', 'overview'],
    queryFn: () => apiFetch<PortalOverview>(`${ROOT}overview/`),
  })
}

export function usePortalApplication(id: string) {
  return useQuery({
    queryKey: ['portal', 'application', id],
    queryFn: () => apiFetch<LicenceApp>(`${ROOT}${id}/`),
    enabled: Boolean(id),
  })
}

export function usePayChannels(enabled: boolean) {
  return useQuery({
    queryKey: ['portal', 'pay-channels'],
    queryFn: () => apiFetch<{ channels: PayChannel[] }>(`${ROOT}pay-channels/`),
    enabled,
  })
}

export function useStartApplication() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { kind: PortalStartKind; model_licence?: string }) =>
      apiFetch<LicenceApp>(ROOT, { method: 'POST', body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['portal'] }),
  })
}

export function usePortalActions(id: string) {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['portal'] })
  const post = <T>(action: string, body?: unknown) =>
    apiFetch<T>(`${ROOT}${id}/${action}/`, { method: 'POST', body })
  const attach = useMutation({
    mutationFn: (documents: Record<string, string[]>) =>
      post<LicenceApp>('documents', { documents }),
    onSuccess: done,
  })
  const submit = useMutation({ mutationFn: () => post<LicenceApp>('submit'), onSuccess: done })
  const withdraw = useMutation({
    mutationFn: (reason: string) => post<LicenceApp>('withdraw', { reason }),
    onSuccess: done,
  })
  const pay = useMutation({
    mutationFn: (channel: string) => post<S['PortalPaymentStarted']>('pay', { channel }),
    onSuccess: done,
  })
  return { attach, submit, withdraw, pay }
}
