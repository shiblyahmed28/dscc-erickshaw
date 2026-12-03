import { apiFetch } from '@/shared/api/client'
import type {
  ChassisRegistrationsReport,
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
