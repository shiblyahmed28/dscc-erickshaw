import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { Chassis } from '../types'

const ROOT = '/fleet/chassis-review'

export type Stage = 'verify' | 'approve'
export type VerifyDecision = 'VERIFIED' | 'RETURNED' | 'REJECTED'

export interface ReviewBatch {
  id: string
  batch_no: string
  submitted_at: string | null
  manufacturer_code: string
  manufacturer_name_bn: string
  manufacturer_name_en: string
  waiting: number
}

export function useReviewBatches(stage: Stage) {
  return useQuery({
    queryKey: ['chassis-review', 'batches', stage],
    queryFn: () => apiFetch<{ results: ReviewBatch[] }>(`${ROOT}/batches/?stage=${stage}`),
  })
}

export function useReviewRows(stage: Stage, batch: string, page = 1) {
  const qs = new URLSearchParams({ stage, page: String(page) })
  if (batch) qs.set('batch', batch)
  return useQuery({
    queryKey: ['chassis-review', 'rows', stage, batch, page],
    queryFn: () => apiFetch<{ count: number; results: Chassis[] }>(`${ROOT}/?${qs.toString()}`),
    placeholderData: keepPreviousData,
  })
}

function useRefresh() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: ['chassis-review'] })
  }
}

export function useVerify() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { decision: VerifyDecision; chassis: string[]; note: string }) =>
      apiFetch<{ count: number }>(`${ROOT}/verify/`, { method: 'POST', body: b }),
    onSuccess: done,
  })
}

export function useDecide() {
  const done = useRefresh()
  return useMutation({
    mutationFn: (b: { approve: boolean; chassis: string[]; note: string }) =>
      apiFetch<{ count: number }>(`${ROOT}/decide/`, { method: 'POST', body: b }),
    onSuccess: done,
  })
}
