import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { apiFetch } from '@/shared/api/client'
import {
  PAGE_SIZE,
  type AuditFilterValues,
  type AuditLogDetail,
  type AuditLogRow,
  type Paginated,
} from '../types'

export function auditQuery(filters: AuditFilterValues, page: number): string {
  const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
  for (const [key, value] of Object.entries(filters)) {
    if (value.trim() !== '') params.set(key, value.trim())
  }
  return params.toString()
}

export function useAuditLogs(filters: AuditFilterValues, page: number) {
  return useQuery({
    queryKey: ['audit', 'list', filters, page],
    queryFn: () =>
      apiFetch<Paginated<AuditLogRow>>(`/core/audit-logs/?${auditQuery(filters, page)}`),
    placeholderData: keepPreviousData,
  })
}

export function useAuditLog(id: number | null) {
  return useQuery({
    queryKey: ['audit', 'detail', id],
    queryFn: () => apiFetch<AuditLogDetail>(`/core/audit-logs/${id}/`),
    enabled: id !== null,
  })
}
