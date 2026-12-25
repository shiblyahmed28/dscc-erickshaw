import { apiFetch } from '@/shared/api/client'
import type {
  ChassisRegistrationsReport,
  FixedReportCatalogEntry,
  FixedReportFilters,
  FixedReportRun,
  ManufacturerProductionReport,
  PayeeRevenueReport,
  ReportDataset,
  ReportDefinition,
  ReportDefinitionInput,
  ReportExport,
  ReportRun,
} from '../types'

type Paginated<T> = { results: T[] }

export async function listReportDefinitions(): Promise<ReportDefinition[]> {
  const response = await apiFetch<ReportDefinition[] | Paginated<ReportDefinition>>(
    '/reports/saved/',
  )
  return Array.isArray(response) ? response : response.results
}

export function getReportDatasets(): Promise<ReportDataset[]> {
  return apiFetch('/reports/datasets/')
}

export function getReportDefinition(id: string): Promise<ReportDefinition> {
  return apiFetch(`/reports/saved/${id}/`)
}

export function createReportDefinition(input: ReportDefinitionInput): Promise<ReportDefinition> {
  return apiFetch('/reports/saved/', { method: 'POST', body: input })
}

export function updateReportDefinition(
  id: string,
  input: ReportDefinitionInput,
): Promise<ReportDefinition> {
  return apiFetch(`/reports/saved/${id}/`, { method: 'PATCH', body: input })
}

export function deleteReportDefinition(id: string): Promise<void> {
  return apiFetch(`/reports/saved/${id}/`, { method: 'DELETE' })
}

export function toggleReportSharing(id: string): Promise<ReportDefinition> {
  return apiFetch(`/reports/saved/${id}/share/`, { method: 'POST', body: {} })
}

export function runReport(id: string): Promise<ReportRun> {
  return apiFetch(`/reports/saved/${id}/run/`, { method: 'POST', body: {} })
}

export function createReportExport(
  definitionId: string,
  format: ReportExport['format'],
): Promise<ReportExport> {
  return apiFetch('/reports/exports/', {
    method: 'POST',
    body: { definition_id: definitionId, format },
  })
}

export function getReportExport(id: string): Promise<ReportExport> {
  return apiFetch(`/reports/exports/${id}/`)
}

export function getReportDownloadUrl(id: string): Promise<{ download_url: string }> {
  return apiFetch(`/reports/exports/${id}/download/`)
}

export function getPayeeRevenueReport(period: string): Promise<PayeeRevenueReport> {
  return apiFetch(`/reports/fixed/revenue-by-payee/?period=${encodeURIComponent(period)}`)
}

/** X5.5: production against quota, one row per (manufacturer, model). */
export function getManufacturerProductionReport(): Promise<ManufacturerProductionReport> {
  return apiFetch('/reports/fixed/manufacturer-production/')
}

/** X5.5: which registration number went to which chassis. */
export function getChassisRegistrations(): Promise<ChassisRegistrationsReport> {
  return apiFetch('/reports/fixed/chassis-registrations/')
}

/** X8.1: the pre-built reports the caller may run — the list is scoped to their permissions. */
export async function getFixedReportCatalog(): Promise<FixedReportCatalogEntry[]> {
  const response = await apiFetch<{ reports: FixedReportCatalogEntry[] }>('/reports/fixed/reports/')
  return response.reports
}

/** X8.1: the filters as the query string the backend's filter parser reads. */
export function fixedReportQuery(filters: FixedReportFilters): string {
  const p = new URLSearchParams()
  p.set('period', filters.period)
  if (filters.period === 'custom') {
    if (filters.from) p.set('from', filters.from)
    if (filters.to) p.set('to', filters.to)
  }
  if (filters.op_zone) p.set('op_zone', filters.op_zone)
  if (filters.ward) p.set('ward', filters.ward)
  if (filters.module) p.set('module', filters.module)
  if (filters.status) p.set('status', filters.status)
  if (filters.maker) p.set('maker', filters.maker)
  return p.toString()
}

/** X8.1: run one pre-built report. */
export function getFixedReport(key: string, filters: FixedReportFilters): Promise<FixedReportRun> {
  return apiFetch(`/reports/fixed/reports/${key}/?${fixedReportQuery(filters)}`)
}

/** X8.1: queue an export of a pre-built report, with the filters it was asked for. */
export function createFixedReportExport(
  key: string,
  format: ReportExport['format'],
  filters: FixedReportFilters,
): Promise<ReportExport> {
  return apiFetch(`/reports/fixed/reports/${key}/export/`, {
    method: 'POST',
    body: { format, filters },
  })
}
