import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { openPdf } from '@/features/fitness/api/fitnessApi'
import {
  type Allocation,
  type AllocationRow,
  type Paged,
  type Replacement,
} from '@/features/tags/api/tagsApi'
import { apiFetch } from '@/shared/api/client'

// X13.2: the manufacturer's own chassis chips (never another maker's: the API answers as if a
// foreign chip did not exist)
const ROOT = '/tags/portal/allocations'

export function usePortalAllocations() {
  return useQuery({
    queryKey: ['tags', 'portal', 'allocations'],
    queryFn: () => apiFetch<Paged<AllocationRow>>(`${ROOT}/?page_size=100`),
    placeholderData: keepPreviousData,
  })
}

export function usePortalAllocation(id: string | null) {
  return useQuery({
    enabled: id !== null,
    queryKey: ['tags', 'portal', 'allocation', id],
    queryFn: () => apiFetch<Allocation>(`${ROOT}/${id}/`),
  })
}

export function usePortalReplacements() {
  return useQuery({
    queryKey: ['tags', 'portal', 'replacements'],
    queryFn: () => apiFetch<Replacement[]>(`${ROOT}/replacements/`),
  })
}

export const portalSheet = (id: string) => openPdf(`${ROOT}/${id}/pdf/`)

export function usePortalChipActions() {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['tags'] })
  return {
    receive: useMutation({
      mutationFn: (id: string) =>
        apiFetch<Allocation>(`${ROOT}/${id}/receive/`, { method: 'POST' }),
      onSuccess: done,
    }),
    install: useMutation({
      mutationFn: (v: { url: string; chassisNo: string; photo: string }) =>
        apiFetch<Allocation>(`${ROOT}/install/`, {
          method: 'POST',
          body: { url: v.url, chassis_no: v.chassisNo, photo: v.photo },
        }),
      onSuccess: done,
    }),
    requestReplacement: useMutation({
      mutationFn: (v: { line: string; reason: string }) =>
        apiFetch<Replacement>(`${ROOT}/replacements/request/`, { method: 'POST', body: v }),
      onSuccess: done,
    }),
  }
}
