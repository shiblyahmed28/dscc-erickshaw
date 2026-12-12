import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type Batch = S['TagBatch']
export type Tag = S['TagRecord']
export type TagEvent = S['TagEvent']
export type Check = S['TagCheck']
export type TagOptions = S['TagOptions']
export type BatchInput = S['TagBatchInput']
export type VerifyInput = S['TagVerifyNfcInput']

export interface Paged<T> {
  count: number
  results: T[]
}

export const PAGE_SIZE = 25
const ROOT = '/tags'

function query(params: Record<string, string | number | undefined>): string {
  const out = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && String(value).trim() !== '') out.set(key, String(value).trim())
  }
  return out.toString()
}

export function useTagOptions() {
  return useQuery({
    queryKey: ['tags', 'options'],
    queryFn: () => apiFetch<TagOptions>(`${ROOT}/options/`),
  })
}

export function useBatches(filters: { q?: string; status?: string; kind?: string }, page: number) {
  const qs = query({ ...filters, page, page_size: PAGE_SIZE })
  return useQuery({
    queryKey: ['tags', 'batches', qs],
    queryFn: () => apiFetch<Paged<Batch>>(`${ROOT}/batches/?${qs}`),
    placeholderData: keepPreviousData,
  })
}

export function useTags(
  filters: { q?: string; kind?: string; status?: string; bound?: string; batch?: string },
  page: number,
) {
  const qs = query({ ...filters, page, page_size: PAGE_SIZE })
  return useQuery({
    queryKey: ['tags', 'tags', qs],
    queryFn: () => apiFetch<Paged<Tag>>(`${ROOT}/tags/?${qs}`),
    placeholderData: keepPreviousData,
  })
}

export function useTagEvents(
  filters: { q?: string; type?: string; tag?: string; failed?: string },
  page: number,
) {
  const qs = query({ ...filters, page, page_size: PAGE_SIZE })
  return useQuery({
    queryKey: ['tags', 'events', qs],
    queryFn: () => apiFetch<Paged<TagEvent>>(`${ROOT}/events/?${qs}`),
    placeholderData: keepPreviousData,
  })
}

/** Every write refreshes the three lists. */
export function useTagActions() {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['tags'] })
  return {
    createBatch: useMutation({
      mutationFn: (body: BatchInput) =>
        apiFetch<Batch>(`${ROOT}/batches/`, { method: 'POST', body }),
      onSuccess: done,
    }),
    exportBatch: useMutation({
      // the encrypted file: kept as the server wrote it (JSON), then saved by the page
      mutationFn: (id: string) =>
        apiFetch<unknown>(`${ROOT}/batches/${id}/export/`, { method: 'POST' }),
      onSuccess: done,
    }),
    importManifest: useMutation({
      mutationFn: ({ id, file }: { id: string; file: File }) => {
        const form = new FormData()
        form.append('file', file)
        return apiFetch<Batch & { created: number; personalised: number; already: boolean }>(
          `${ROOT}/batches/${id}/import-manifest/`,
          { method: 'POST', body: form },
        )
      },
      onSuccess: done,
    }),
    closeBatch: useMutation({
      mutationFn: (id: string) =>
        apiFetch<Batch>(`${ROOT}/batches/${id}/close/`, { method: 'POST' }),
      onSuccess: done,
    }),
    block: useMutation({
      mutationFn: ({ id, reason }: { id: string; reason: string }) =>
        apiFetch<Tag>(`${ROOT}/tags/${id}/block/`, { method: 'POST', body: { reason } }),
      onSuccess: done,
    }),
    unblock: useMutation({
      mutationFn: ({ id, reason }: { id: string; reason: string }) =>
        apiFetch<Tag>(`${ROOT}/tags/${id}/unblock/`, { method: 'POST', body: { reason } }),
      onSuccess: done,
    }),
    verify: useMutation({
      // the tap address goes in the body, never in the address bar
      mutationFn: (body: VerifyInput) =>
        apiFetch<Check>(`${ROOT}/verify/nfc/`, { method: 'POST', body }),
      onSuccess: done,
    }),
  }
}
